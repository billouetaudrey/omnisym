import base64
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import httpx

from app.bencode import sanitize_filename
from app.config import logger
from app.state import settings_db
from app.storage import _configured_cpu_threshold, _throttled_stream_slot, apply_io_cpu_optimizations, cpu_monitor, get_auto_cpu_threshold, pace_transfer_chunk

MEGA_API_URL = "https://g.api.mega.co.nz/cs"

MEGA_ERROR_MESSAGES: Dict[int, str] = {
    -2: "Arguments invalides dans le lien Mega",
    -6: "Trop de requêtes Mega, réessayez plus tard",
    -9: "Fichier ou dossier Mega introuvable (supprimé ou lien invalide)",
    -11: "Accès refusé par Mega",
    -14: "Clé de déchiffrement Mega invalide",
    -16: "Compte ou lien Mega bloqué/suspendu par Mega (-16)",
    -17: "Quota de bande passante Mega dépassé",
    -18: "Ressource Mega temporairement indisponible",
}


def _b64_url_decode(data: str) -> bytes:
    clean = data.strip().replace("-", "+").replace("_", "/")
    clean += "=" * (-len(clean) % 4)
    return base64.b64decode(clean)


def _aes_ecb_decrypt(data: bytes, key: bytes) -> bytes:
    proc = subprocess.run(
        ["openssl", "enc", "-d", "-aes-128-ecb", "-K", key.hex(), "-nopad"],
        input=data,
        capture_output=True,
        check=True,
    )
    return proc.stdout


def _aes_cbc_decrypt(data: bytes, key: bytes) -> bytes:
    proc = subprocess.run(
        ["openssl", "enc", "-d", "-aes-128-cbc", "-K", key.hex(), "-iv", "00" * 16, "-nopad"],
        input=data,
        capture_output=True,
        check=True,
    )
    return proc.stdout


def _derive_file_key_iv(raw_key: bytes) -> Tuple[bytes, bytes]:
    if len(raw_key) < 32:
        raise ValueError("Clé de fichier Mega invalide (longueur insuffisante)")
    aes_key = bytes(a ^ b for a, b in zip(raw_key[:16], raw_key[16:32]))
    iv = raw_key[16:24] + b"\x00" * 8
    return aes_key, iv


def _decrypt_mega_attrs(enc_attrs_b64: str, aes_key: bytes) -> Dict[str, Any]:
    raw_enc = _b64_url_decode(enc_attrs_b64)
    if not raw_enc:
        return {}
    # Aligner sur 16 octets si nécessaire
    rem = len(raw_enc) % 16
    if rem:
        raw_enc += b"\x00" * (16 - rem)
    dec = _aes_cbc_decrypt(raw_enc, aes_key).rstrip(b"\x00")
    if dec.startswith(b"MEGA{"):
        try:
            return json.loads(dec[4:].decode("utf-8", errors="replace"))
        except json.JSONDecodeError:
            return {}
    return {}


def parse_mega_url(url: str) -> Optional[Dict[str, str]]:
    """
    Analyse une URL Mega.nz (fichier ou dossier, format moderne ou legacy #! / #F!).
    Retourne None si l'URL n'est pas un lien Mega reconnu.
    """
    raw = (url or "").strip()
    if not raw:
        return None
    parsed = urlparse(raw)
    host = (parsed.netloc or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if host not in ("mega.nz", "mega.co.nz"):
        return None

    path = parsed.path or ""
    frag = parsed.fragment or ""

    # Format moderne: /file/<id>#<key>
    m_file = re.match(r"^/file/([A-Za-z0-9_-]+)$", path)
    if m_file and frag:
        key_part = frag.split("/", 1)[0]
        return {"kind": "file", "id": m_file.group(1), "key": key_part, "sub_id": "", "sub_kind": ""}

    # Format moderne: /folder/<id>#<key>(/file/<sub_id>|/folder/<sub_id>)?
    m_folder = re.match(r"^/folder/([A-Za-z0-9_-]+)$", path)
    if m_folder and frag:
        sub_match = re.match(r"^([A-Za-z0-9_-]+)(?:/(file|folder)/([A-Za-z0-9_-]+))?$", frag)
        if sub_match:
            return {
                "kind": "folder",
                "id": m_folder.group(1),
                "key": sub_match.group(1),
                "sub_kind": sub_match.group(2) or "",
                "sub_id": sub_match.group(3) or "",
            }

    # Format legacy: #!<id>!<key> ou #F!<id>!<key>(!<sub_id>)?
    if frag.startswith("!"):
        parts = frag[1:].split("!")
        if len(parts) >= 2:
            return {"kind": "file", "id": parts[0], "key": parts[1], "sub_id": "", "sub_kind": ""}
    elif frag.startswith("F!"):
        parts = frag[2:].split("!")
        if len(parts) >= 2:
            return {
                "kind": "folder",
                "id": parts[0],
                "key": parts[1],
                "sub_kind": "folder" if len(parts) >= 3 and parts[2] else "",
                "sub_id": parts[2] if len(parts) >= 3 else "",
            }

    return None


def is_mega_url(url: str) -> bool:
    return parse_mega_url(url) is not None


def _mega_api_call(
    client: httpx.Client,
    payload: List[Dict[str, Any]],
    folder_id: Optional[str] = None,
) -> Any:
    params: Dict[str, Any] = {"id": int(time.time() * 1000) % 1000000}
    if folder_id:
        params["n"] = folder_id
    resp = client.post(MEGA_API_URL, params=params, json=payload, timeout=25.0)
    resp.raise_for_status()
    data = resp.json()
    if isinstance(data, int) and data < 0:
        raise RuntimeError(MEGA_ERROR_MESSAGES.get(data, f"Erreur API Mega ({data})"))
    if isinstance(data, list) and data and isinstance(data[0], int) and data[0] < 0:
        code = data[0]
        raise RuntimeError(MEGA_ERROR_MESSAGES.get(code, f"Erreur API Mega ({code})"))
    return data


def resolve_mega_link(url: str) -> Dict[str, Any]:
    """
    Résout un lien Mega.nz (fichier ou dossier) et retourne ses métadonnées déchiffrées.
    """
    parsed = parse_mega_url(url)
    if not parsed:
        raise RuntimeError("Lien Mega.nz invalide ou format non pris en charge")

    with httpx.Client(follow_redirects=True, timeout=25.0) as client:
        if parsed["kind"] == "file":
            raw_key = _b64_url_decode(parsed["key"])
            aes_key, iv = _derive_file_key_iv(raw_key)
            res = _mega_api_call(client, [{"a": "g", "g": 1, "p": parsed["id"]}])
            entry = res[0] if isinstance(res, list) else res
            if not isinstance(entry, dict) or not entry.get("g"):
                raise RuntimeError("Mega n'a retourné aucun lien de téléchargement")
            attrs = _decrypt_mega_attrs(entry.get("at", ""), aes_key)
            fname = sanitize_filename(str(attrs.get("n") or f"mega_{parsed['id']}")) or f"mega_{parsed['id']}"
            size = int(entry.get("s") or 0)
            return {
                "is_mega": True,
                "is_folder": False,
                "name": fname,
                "size": size,
                "files": [
                    {
                        "node_id": parsed["id"],
                        "folder_id": "",
                        "rel_path": fname,
                        "size": size,
                        "key_hex": aes_key.hex(),
                        "iv_hex": iv.hex(),
                    }
                ],
            }

        # Dossier Mega
        folder_id = parsed["id"]
        folder_key = _b64_url_decode(parsed["key"])[:16]
        if len(folder_key) < 16:
            raise RuntimeError("Clé de dossier Mega invalide")

        res = _mega_api_call(client, [{"a": "f", "c": 1, "r": 1, "ca": 1}], folder_id=folder_id)
        root_obj = res[0] if isinstance(res, list) else res
        raw_nodes = root_obj.get("f", []) if isinstance(root_obj, dict) else []
        if not raw_nodes:
            raise RuntimeError("Dossier Mega vide ou inaccessible")

        decrypted_nodes: Dict[str, Dict[str, Any]] = {}
        root_candidates: List[str] = []

        for node in raw_nodes:
            nh = str(node.get("h") or "")
            nt = int(node.get("t", 0))
            if nt not in (0, 1) or not nh:
                continue

            enc_k_bytes: Optional[bytes] = None
            k_str = str(node.get("k") or "")
            parts = [p for p in k_str.split("/") if ":" in p]
            # Privilégier la clé correspondant à l'ID du dossier partagé
            parts.sort(key=lambda p: 0 if p.startswith(f"{folder_id}:") else 1)
            for part in parts:
                try:
                    candidate = _b64_url_decode(part.split(":", 1)[1])
                    if len(candidate) in (16, 32):
                        enc_k_bytes = candidate
                        break
                except Exception:
                    continue
            if not enc_k_bytes:
                continue

            try:
                dec_k = _aes_ecb_decrypt(enc_k_bytes, folder_key)
                if nt == 0:
                    aes_k, iv_bytes = _derive_file_key_iv(dec_k)
                    iv_hex = iv_bytes.hex()
                else:
                    aes_k = dec_k[:16]
                    iv_hex = ""
                attrs = _decrypt_mega_attrs(str(node.get("a") or ""), aes_k)
            except Exception:
                continue

            node_name = sanitize_filename(str(attrs.get("n") or nh)) or nh
            decrypted_nodes[nh] = {
                "h": nh,
                "p": str(node.get("p") or ""),
                "t": nt,
                "s": int(node.get("s") or 0),
                "name": node_name,
                "key_hex": aes_k.hex(),
                "iv_hex": iv_hex,
            }

        for nh, info in decrypted_nodes.items():
            if info["p"] not in decrypted_nodes:
                root_candidates.append(nh)

        # Sous-sélection éventuelle /file/<sub_id> ou /folder/<sub_id>
        sub_kind = parsed.get("sub_kind", "")
        sub_id = parsed.get("sub_id", "")
        if sub_kind == "file" and sub_id in decrypted_nodes and decrypted_nodes[sub_id]["t"] == 0:
            f_node = decrypted_nodes[sub_id]
            return {
                "is_mega": True,
                "is_folder": False,
                "name": f_node["name"],
                "size": f_node["s"],
                "files": [
                    {
                        "node_id": f_node["h"],
                        "folder_id": folder_id,
                        "rel_path": f_node["name"],
                        "size": f_node["s"],
                        "key_hex": f_node["key_hex"],
                        "iv_hex": f_node["iv_hex"],
                    }
                ],
            }

        def _build_rel_path(nh: str) -> str:
            segs: List[str] = []
            cur = nh
            seen = set()
            while cur in decrypted_nodes and cur not in seen:
                seen.add(cur)
                segs.append(decrypted_nodes[cur]["name"])
                if sub_kind == "folder" and sub_id and cur == sub_id:
                    break
                cur = decrypted_nodes[cur]["p"]
            segs.reverse()
            return "/".join(segs)

        def _is_under_sub(nh: str) -> bool:
            if not (sub_kind == "folder" and sub_id):
                return True
            cur = nh
            seen = set()
            while cur in decrypted_nodes and cur not in seen:
                if cur == sub_id:
                    return True
                seen.add(cur)
                cur = decrypted_nodes[cur]["p"]
            return False

        files_list: List[Dict[str, Any]] = []
        for nh, info in decrypted_nodes.items():
            if info["t"] != 0:
                continue
            if not _is_under_sub(nh):
                continue
            files_list.append(
                {
                    "node_id": nh,
                    "folder_id": folder_id,
                    "rel_path": _build_rel_path(nh),
                    "size": info["s"],
                    "key_hex": info["key_hex"],
                    "iv_hex": info["iv_hex"],
                }
            )

        if not files_list:
            raise RuntimeError("Aucun fichier trouvé dans ce dossier Mega")

        if sub_kind == "folder" and sub_id in decrypted_nodes:
            root_name = decrypted_nodes[sub_id]["name"]
        elif root_candidates:
            root_name = decrypted_nodes[root_candidates[0]]["name"]
        else:
            root_name = f"mega_{folder_id}"

        total_size = sum(int(f["size"] or 0) for f in files_list)
        return {
            "is_mega": True,
            "is_folder": True,
            "name": root_name,
            "size": total_size,
            "files": files_list,
        }


def _fetch_mega_file_download_url(client: httpx.Client, file_entry: Dict[str, Any]) -> str:
    node_id = str(file_entry["node_id"])
    folder_id = str(file_entry.get("folder_id") or "")
    if folder_id:
        res = _mega_api_call(client, [{"a": "g", "g": 1, "n": node_id}], folder_id=folder_id)
    else:
        res = _mega_api_call(client, [{"a": "g", "g": 1, "p": node_id}])
    entry = res[0] if isinstance(res, list) else res
    if not isinstance(entry, dict) or not entry.get("g"):
        raise RuntimeError(f"Impossible d'obtenir l'URL de téléchargement Mega pour {node_id}")
    return str(entry["g"])


def _fetch_mega_batch_download_urls(
    client: httpx.Client, batch: List[Dict[str, Any]]
) -> List[str]:
    """Résout jusqu'à N URLs de téléchargement Mega en un seul appel API batch."""
    if not batch:
        return []
    if len(batch) == 1:
        return [_fetch_mega_file_download_url(client, batch[0])]
    folder_id = str(batch[0].get("folder_id") or "")
    payload = [
        ({"a": "g", "g": 1, "n": str(f["node_id"])} if folder_id else {"a": "g", "g": 1, "p": str(f["node_id"])})
        for f in batch
    ]
    res = _mega_api_call(client, payload, folder_id=folder_id or None)
    if not isinstance(res, list) or len(res) != len(batch):
        return [_fetch_mega_file_download_url(client, f) for f in batch]
    urls: List[str] = []
    for f_entry, entry in zip(batch, res):
        if isinstance(entry, int) and entry < 0:
            raise RuntimeError(MEGA_ERROR_MESSAGES.get(entry, f"Erreur API Mega ({entry})"))
        if not isinstance(entry, dict) or not entry.get("g"):
            raise RuntimeError(f"Impossible d'obtenir l'URL de téléchargement Mega pour {f_entry['node_id']}")
        urls.append(str(entry["g"]))
    return urls


def _stream_and_decrypt_mega_file(
    client: httpx.Client,
    dl_url: str,
    dst: Path,
    tmp_dst: Path,
    key_hex: str,
    iv_hex: str,
    expected_size: int,
    already_copied: int,
    total_expected: int,
    speed_limit_bytes: int = 0,
    progress_callback: Optional[Callable[[int, int, float], None]] = None,
) -> int:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if tmp_dst.exists():
        tmp_dst.unlink(missing_ok=True)

    chunk_size = 1024 * 1024
    resource_prot = settings_db.get("system_resource_protection", True)
    raw_thresh = settings_db.get("throttle_cpu_threshold", 0)
    try:
        cfg_thresh = int(raw_thresh)
    except (ValueError, TypeError):
        cfg_thresh = 0
    cpu_threshold = float(cfg_thresh if cfg_thresh > 0 else get_auto_cpu_threshold())

    copied = 0
    bytes_since_evict = 0
    bytes_since_sync = 0
    last_pressure = 0.0
    last_callback_time = time.time()
    last_callback_bytes = 0
    t_start = last_callback_time

    proc: Optional[subprocess.Popen] = None
    try:
        with _throttled_stream_slot(), open(tmp_dst, "wb") as fdst:
            if resource_prot:
                apply_io_cpu_optimizations(None, fdst.fileno())
            proc = subprocess.Popen(
                ["openssl", "enc", "-d", "-aes-128-ctr", "-K", key_hex, "-iv", iv_hex, "-nopad"],
                stdin=subprocess.PIPE,
                stdout=fdst,
                stderr=subprocess.PIPE,
            )
            assert proc.stdin is not None
            with client.stream("GET", dl_url, timeout=120.0) as resp:
                resp.raise_for_status()
                for chunk in resp.iter_bytes(chunk_size=chunk_size):
                    chunk_start = time.time()
                    if not chunk:
                        continue
                    proc.stdin.write(chunk)
                    buf_len = len(chunk)
                    copied += buf_len

                    if resource_prot:
                        bytes_since_evict += buf_len
                        if bytes_since_evict >= 4 * 1048576:
                            bytes_since_sync += bytes_since_evict
                            if (last_pressure >= 0.25 and bytes_since_sync >= 16 * 1048576) or bytes_since_sync >= 32 * 1048576:
                                try:
                                    if hasattr(os, "fdatasync"):
                                        os.fdatasync(fdst.fileno())
                                except Exception:
                                    pass
                                bytes_since_sync = 0
                            if hasattr(os, "posix_fadvise"):
                                try:
                                    os.posix_fadvise(fdst.fileno(), max(0, copied - bytes_since_evict - 1048576), bytes_since_evict, os.POSIX_FADV_DONTNEED)
                                except Exception:
                                    pass
                            bytes_since_evict = 0
                    last_pressure = pace_transfer_chunk(buf_len, chunk_start, speed_limit_bytes, resource_prot, _configured_cpu_threshold())

                    now = time.time()
                    if progress_callback and (now - last_callback_time >= 0.5):
                        interval_bytes = copied - last_callback_bytes
                        interval_time = max(0.001, now - last_callback_time)
                        instant_speed = interval_bytes / interval_time
                        progress_callback(already_copied + copied, total_expected, instant_speed)
                        last_callback_time = now
                        last_callback_bytes = copied

            proc.stdin.close()
            rc = proc.wait()
            if resource_prot and hasattr(os, "posix_fadvise"):
                try: os.posix_fadvise(fdst.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
                except Exception: pass
            if rc != 0:
                err_txt = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
                raise RuntimeError(f"Échec déchiffrement Mega (openssl code {rc}) : {err_txt}")

        os.replace(tmp_dst, dst)
    except Exception:
        if proc and proc.poll() is None:
            try:
                proc.kill()
                proc.wait(timeout=3)
            except Exception:
                pass
        if tmp_dst.exists():
            try:
                tmp_dst.unlink(missing_ok=True)
            except OSError:
                pass
        raise

    if progress_callback:
        total_time = max(0.001, time.time() - t_start)
        progress_callback(already_copied + copied, total_expected, copied / total_time)

    return copied if copied > 0 else expected_size


def download_mega_files(
    mega_info: Dict[str, Any],
    target_dir: Path,
    item_id: str,
    speed_limit_bytes: int = 0,
    progress_callback: Optional[Callable[[int, int, float], None]] = None,
) -> Tuple[str, List[str], int, float]:
    """
    Télécharge et déchiffre nativement un fichier ou un dossier Mega.nz dans target_dir.
    Retourne (content_path, linked_paths, total_copied, duration).
    """
    files = mega_info.get("files") or []
    if not files:
        raise RuntimeError("Aucun fichier Mega à télécharger")

    target_dir.mkdir(parents=True, exist_ok=True)
    total_expected = int(mega_info.get("size") or sum(int(f.get("size") or 0) for f in files))
    is_folder = bool(mega_info.get("is_folder"))
    root_name = sanitize_filename(str(mega_info.get("name") or "mega_download")) or "mega_download"

    t_start = time.time()
    already_copied = 0
    created_paths: List[str] = []

    with httpx.Client(follow_redirects=True, timeout=60.0) as client:
        pending: List[Tuple[Dict[str, Any], Path, int]] = []
        for idx, f_entry in enumerate(files):
            rel = str(f_entry.get("rel_path") or f"file_{idx}")
            safe_parts = [sanitize_filename(p) for p in rel.split("/") if p and p not in (".", "..")]
            if not safe_parts:
                safe_parts = [f"file_{idx}"]
            dst = target_dir.joinpath(*safe_parts)
            exp_size = int(f_entry.get("size") or 0)

            if dst.exists() and not dst.is_symlink() and exp_size > 0 and dst.stat().st_size == exp_size:
                already_copied += exp_size
                created_paths.append(str(dst))
                if progress_callback:
                    progress_callback(already_copied, total_expected, 0.0)
                continue
            pending.append((f_entry, dst, exp_size))

        batch_size = 20
        for b_start in range(0, len(pending), batch_size):
            chunk = pending[b_start : b_start + batch_size]
            dl_urls = _fetch_mega_batch_download_urls(client, [item[0] for item in chunk])
            for (f_entry, dst, exp_size), dl_url in zip(chunk, dl_urls):
                tmp_dst = dst.with_name(f".{dst.name}.{item_id[:8]}.part")
                copied = _stream_and_decrypt_mega_file(
                    client=client,
                    dl_url=dl_url,
                    dst=dst,
                    tmp_dst=tmp_dst,
                    key_hex=str(f_entry["key_hex"]),
                    iv_hex=str(f_entry["iv_hex"]),
                    expected_size=exp_size,
                    already_copied=already_copied,
                    total_expected=total_expected,
                    speed_limit_bytes=speed_limit_bytes,
                    progress_callback=progress_callback,
                )
                already_copied += copied
                created_paths.append(str(dst))

    duration = max(0.001, time.time() - t_start)
    if is_folder:
        content_path = str(target_dir / root_name)
    else:
        content_path = created_paths[0] if created_paths else str(target_dir)
    logger.info(f"Mega.nz téléchargé ({len(created_paths)} fichier(s)) -> {content_path} en {duration:.1f}s")
    return content_path, created_paths, already_copied, duration
