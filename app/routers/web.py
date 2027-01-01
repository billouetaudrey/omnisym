from app.worker import wake_worker
import asyncio
import hashlib
import html
import os
import re
import time
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, File, Form, Request, Response, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from app.alldebrid import (
    alldebrid_get_statuses,
    alldebrid_upload_file,
    alldebrid_upload_magnet,
    check_alldebrid_api_health,
)
from app.bencode import get_subfolder_name, parse_magnet_uri, parse_torrent_bytes, parse_torrent_files, sanitize_filename
from app.config import APP_VERSION, DEFAULT_SERVICES, DEFAULT_SETTINGS, GITHUB_URL, logger
from app.providers import SUPPORTED_PROVIDERS, get_provider, normalize_provider_name
from app.storage import get_auto_cpu_threshold, get_disk_usage_info, resolve_effective_save_dir
from app.updater import check_for_updates, perform_update
from app.state import (
    api_health,
    categories_db,
    get_arr_instances,
    get_services_config,
    rebuild_categories,
    resolve_service,
    save_state,
    settings_db,
    state_lock,
    torrents_db,
)

from app.state import get_ddl_download_dir, set_ddl_download_dir

from app.state import get_ddl_download_dir, set_ddl_download_dir

router = APIRouter()

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"


def _get_allowed_dest_roots(base_fallback: Optional[Path] = None) -> List[Path]:
    """Retourne les racines de destination autorisées (résolues via Path.resolve)."""
    raw_candidates: List[str] = [
        str(settings_db.get("download_base_dir") or "").strip(),
        str(settings_db.get("symlinks_base_dir") or "").strip(),
        str(settings_db.get("ddl_download_dir") or "").strip(),
        str(get_ddl_download_dir()),
        str(settings_db.get("media_root") or "").strip(),
        str(os.getenv("MEDIA_ROOT") or "").strip(),
        "/mnt/virtual",
        "/mnt/virtual/Medias",
    ]
    if base_fallback is not None:
        raw_candidates.append(str(base_fallback))
    scan_paths = str(settings_db.get("media_scan_paths") or "").strip()
    if scan_paths:
        raw_candidates.extend(p.strip() for p in scan_paths.split(",") if p.strip())
    for svc_key in get_services_config():
        _, svc_dir = resolve_service(svc_key)
        raw_candidates.append(str(svc_dir))
    for cat_data in categories_db.values():
        if isinstance(cat_data, dict) and cat_data.get("savePath"):
            raw_candidates.append(str(cat_data["savePath"]).strip())

    roots: List[Path] = []
    seen = set()
    for raw in raw_candidates:
        if not raw:
            continue
        resolved_root = Path(raw).resolve(strict=False)
        if resolved_root == Path("/"):
            continue
        key = str(resolved_root)
        if key not in seen:
            seen.add(key)
            roots.append(resolved_root)
    return roots


def _validate_custom_dest_path(raw_path: str, base_fallback: Optional[Path] = None) -> Path:
    """Valide un dossier de destination personnalisé via résolution réelle et racines autorisées."""
    cleaned = (raw_path or "").strip()
    if not cleaned or "\x00" in cleaned:
        raise ValueError("Chemin de destination invalide.")
    candidate = Path(cleaned)
    if not candidate.is_absolute():
        base = base_fallback or Path(settings_db.get("download_base_dir") or "/mnt/virtual/Medias/DL")
        candidate = base / candidate
    resolved = candidate.resolve(strict=False)

    rclone_raw = str(settings_db.get("rclone_mount_dir") or "").strip()
    if rclone_raw:
        rclone_resolved = Path(rclone_raw).resolve(strict=False)
        if resolved == rclone_resolved or rclone_resolved in resolved.parents:
            raise ValueError("Le dossier de destination ne peut pas être dans le montage rclone.")

    allowed_roots = _get_allowed_dest_roots(base_fallback=base_fallback)
    if not any(resolved == root or root in resolved.parents for root in allowed_roots):
        raise ValueError("Chemin de destination en dehors des dossiers autorisés.")
    return resolved


def _update_auto_subfolder_on_rename(entry: Dict[str, Any], new_name: str) -> None:
    """Met à jour save_path/content_path lors d'un renommage cloud si subfolder_mode == 'auto'."""
    if (
        entry.get("subfolder_mode") == "auto"
        and entry.get("state") not in ("copying", "pausedUP", "stalledUP")
    ):
        cur_sp = entry.get("save_path")
        if cur_sp and entry.get("subfolder_resolved"):
            base_svc_dir = Path(cur_sp).parent
        else:
            _, base_svc_dir = resolve_service(entry.get("category", ""))
        sub_n = get_subfolder_name(new_name)
        new_sdir = base_svc_dir / sub_n
        new_sdir.mkdir(parents=True, exist_ok=True)
        entry["save_path"] = str(new_sdir)
        entry["content_path"] = str(new_sdir / sanitize_filename(new_name))


@router.get("/api/version/check")
async def api_version_check(force: bool = False, lang: Optional[str] = None):
    ui_lang = (lang or settings_db.get("ui_language") or "fr").strip().lower()
    if ui_lang not in ("fr", "en"):
        ui_lang = "fr"
    auto_enabled = bool(settings_db.get("check_updates_enabled", True))
    if not force and not auto_enabled:
        from app.updater import detect_environment
        return JSONResponse(
            {
                "ok": True,
                "disabled": True,
                "auto_check_enabled": False,
                "error": None,
                "current_version": APP_VERSION,
                "latest_version": APP_VERSION,
                "update_available": False,
                "changelog": "",
                "github_url": GITHUB_URL,
                "changelog_url": f"{GITHUB_URL}/blob/main/{'CHANGELOG.fr.md' if ui_lang == 'fr' else 'CHANGELOG.md'}",
                "env": detect_environment(),
                "checked_at": int(time.time()),
            },
            headers={"Cache-Control": "no-store"},
        )
    res = await check_for_updates(force=force, lang=ui_lang)
    res["auto_check_enabled"] = auto_enabled
    res["disabled"] = False
    return JSONResponse(res, headers={"Cache-Control": "no-store"})


@router.post("/api/version/update")
async def api_version_update():
    res = await perform_update()
    status_code = 200 if res.get("ok") else (409 if res.get("code") == "read_only" else 400)
    return JSONResponse(res, status_code=status_code, headers={"Cache-Control": "no-store"})


@router.get("/api/debug/tasks")
async def debug_tasks():
    tasks = []
    for t in asyncio.all_tasks():
        tasks.append({
            "name": t.get_name(),
            "done": t.done(),
            "cancelled": t.cancelled(),
            "exception": str(t.exception()) if t.done() and not t.cancelled() else None,
            "coro": str(t.get_coro()),
        })
    return JSONResponse(tasks)


_DISK_UI_CACHE: Dict[str, Any] = {"ts": 0.0, "threshold": None, "data": None}


async def _get_cached_disk_status() -> Dict[str, Any]:
    """Retourne les informations d'espace disque avec un cache léger de 15s pour /api/ui/queue."""
    now = time.time()
    raw_t = settings_db.get("disk_free_threshold_gb", 20.0)
    try:
        cur_t = max(0.0, float(raw_t if raw_t is not None else 20.0))
    except (ValueError, TypeError):
        cur_t = 20.0
    if _DISK_UI_CACHE["data"] is not None and _DISK_UI_CACHE["threshold"] == cur_t and (now - _DISK_UI_CACHE["ts"]) < 15.0:
        return _DISK_UI_CACHE["data"]
    data = await asyncio.to_thread(get_disk_usage_info, cur_t)
    _DISK_UI_CACHE["ts"] = now
    _DISK_UI_CACHE["threshold"] = cur_t
    _DISK_UI_CACHE["data"] = data
    return data


@router.get("/api/system/disk")
async def api_system_disk():
    """Retourne l'état détaillé de l'espace disque libre et des alertes de seuil en direct."""
    data = await asyncio.to_thread(get_disk_usage_info)
    _DISK_UI_CACHE["ts"] = time.time()
    _DISK_UI_CACHE["threshold"] = data.get("threshold_gb")
    _DISK_UI_CACHE["data"] = data
    return JSONResponse(data, headers={"Cache-Control": "no-store"})


_SYS_METRICS_CACHE: Dict[str, Any] = {"ts": 0.0, "data": None}


def _read_system_metrics_base() -> Dict[str, Any]:
    """Lit les métriques CPU / I/O wait / load sans sous-processus via CPULoadMonitor."""
    from app.storage import cpu_monitor
    try:
        m = cpu_monitor.get_metrics()
        has_stat = cpu_monitor._last_total > 0.0
        cpu_pct = round(float(m.get("cpu_pct", 0.0)), 1) if has_stat else None
        iow_pct = round(float(m.get("iowait_pct", 0.0)), 1) if has_stat else None
        load1 = round(float(m.get("load1", 0.0)), 2) if os.path.exists("/proc/loadavg") else None
        cores = int(m.get("cores", 1) or 1)
        psi_some = round(float(m.get("psi_some", 0.0)), 1)
    except Exception:
        cpu_pct = None
        iow_pct = None
        load1 = None
        cores = os.cpu_count() or 1
        psi_some = 0.0
    return {
        "cpu_percent": cpu_pct,
        "io_wait_percent": iow_pct,
        "psi_io_some": psi_some,
        "load": load1,
        "cores": cores,
    }


async def _get_cached_system_metrics(speed_limit_status: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Retourne les métriques CPU/I/O (cache 2.5s) et l'état ResourceGuard en mémoire."""
    now = time.time()
    if _SYS_METRICS_CACHE["data"] is None or (now - _SYS_METRICS_CACHE["ts"]) >= 2.5:
        base = await asyncio.to_thread(_read_system_metrics_base)
        _SYS_METRICS_CACHE["ts"] = now
        _SYS_METRICS_CACHE["data"] = base
    else:
        base = _SYS_METRICS_CACHE["data"]

    if not isinstance(speed_limit_status, dict):
        from app.storage import get_speed_limit_status
        speed_limit_status = get_speed_limit_status()

    rg_enabled = bool(settings_db.get("system_resource_protection", True))
    rg_active = bool(speed_limit_status.get("adaptive_active", False))
    rg_cap = float(speed_limit_status.get("adaptive_mb", 0.0) or 0.0) if rg_active else None
    rg_pressure = float(speed_limit_status.get("pressure", 0.0) or 0.0) if rg_active else 0.0
    return {
        **base,
        "resource_guard": {
            "enabled": rg_enabled,
            "active": rg_active,
            "cap_mb_s": rg_cap,
            "load": base.get("load"),
            "pressure": rg_pressure,
        },
    }


@router.get("/api/system/metrics")
async def api_system_metrics():
    """Retourne les métriques légères CPU, I/O wait et état ResourceGuard (cache 2.5s)."""
    data = await _get_cached_system_metrics()
    return JSONResponse(data, headers={"Cache-Control": "no-store"})


@router.get("/api/ui/queue")
async def ui_queue_feed():
    async with state_lock:
        items_sorted = sorted(torrents_db.items(), key=lambda kv: kv[1].get("added_on", 0), reverse=True)
        payload = [
            {
                "hash": h,
                "ad_id": item.get("ad_id", "-"),
                "name": item.get("name") or h,
                "size": int(item.get("size") or 0),
                "category": item.get("category") or "",
                "transfer_mode": item.get("transfer_mode") or resolve_service(item.get("category", ""))[0],
                "save_path": item.get("save_path") or "",
                "state": item.get("state") or "downloading",
                "progress": float(item.get("progress") or 0.0),
                "dlspeed": (
                    int(item.get("dlspeed") or 0)
                    if (item.get("state") == "copying" or (item.get("is_ddl") and item.get("state") == "downloading"))
                    else 0
                ),
                "avg_speed": int(item.get("avg_speed") or 0),
                "error_msg": item.get("error_msg") or "",
                "is_ddl": bool(item.get("is_ddl", False)),
                "download_url": item.get("download_url") or "",
                "source_link": (
                    (item.get("original_url") or "")
                    if item.get("is_ddl")
                    else (item.get("magnet_uri") or f"magnet:?xt=urn:btih:{h}")
                ),
                "is_debrided": bool(
                    item.get("is_debrided")
                    or item.get("state") in ("copying", "checkingDL", "pausedUP", "stalledUP")
                    or (item.get("is_ddl") and (bool(item.get("download_url")) or bool(item.get("is_mega")) or bool(item.get("is_ad_folder"))))
                ),
                "debrid_cached": bool(item.get("debrid_cached", False)),
                "seeders": int(item.get("seeders") or 0),
                "cloud_status": str(item.get("cloud_status") or ""),
                "cloud_speed": int(item.get("cloud_speed") or 0),
                "retry_status": str(item.get("retry_status") or ""),
                "retry_attempt": int(item.get("rclone_retry_attempt") or 0),
                "retry_total": int(item.get("rclone_retry_total") or 0),
                "retry_remaining": max(0, int(item.get("rclone_next_retry_ts", 0) - time.time())) if item.get("rclone_next_retry_ts") else 0,
                "eta": int(item.get("eta") or 0),
                "ready_since": int(item.get("ready_since") or 0),
                "added_on": int(item.get("added_on") or 0),
                "folder_total_files": sum(
                    1
                    for f in (
                        item.get("folder_files")
                        or item.get("ad_redirect_links")
                        or (item.get("mega_info") or {}).get("files")
                        or []
                    )
                    if not isinstance(f, dict) or f.get("status") != "excluded"
                ),
                "folder_done_files": sum(1 for f in (item.get("folder_files") or []) if f.get("status") == "done"),
                "files": [
                    {
                        "name": str(f.get("name") or f"Fichier #{i + 1}"),
                        "size": int(f.get("size") or 0),
                        "status": str(f.get("status") or "pending"),
                        "progress": float(f.get("progress") or (1.0 if f.get("status") == "done" else 0.0)),
                    }
                    for i, f in enumerate(item.get("folder_files") or [])
                    if isinstance(f, dict)
                ],
                "conflict_info": item.get("conflict_info") or None,
                "conflict_action": item.get("conflict_action") or "",
                "force_start": bool(item.get("force_start", False)),
            }
            for h, item in items_sorted
        ]
        last_stat = dict(settings_db.get("last_download_stat", {}))
        global_stat = dict(settings_db.get("global_download_stat", {}))
        max_concurrent = int(settings_db.get("max_concurrent_downloads", 3))
        active_dl_count = sum(
            1 for it in torrents_db.values()
            if it.get("state") == "copying" or (it.get("is_ddl") and it.get("state") in ("copying", "downloading"))
        )
        total_cloud_spd = sum(
            int(it.get("cloud_speed") or 0)
            for it in torrents_db.values()
            if not it.get("is_debrided") and it.get("state") not in ("pausedUP", "stalledUP", "pausedDL", "error")
        )
        total_local_spd = sum(
            int(it.get("dlspeed") or 0)
            for it in torrents_db.values()
            if it.get("state") == "copying" or (it.get("is_ddl") and it.get("state") == "downloading")
        )
    from app.storage import get_speed_limit_status
    speed_limit_status = get_speed_limit_status()
    disk_status = await _get_cached_disk_status()
    system_metrics = await _get_cached_system_metrics(speed_limit_status)
    return JSONResponse(
        {
            "items": payload,
            "api_health": dict(api_health),
            "last_download_stat": last_stat,
            "global_download_stat": global_stat,
            "download_speed_limit": float(settings_db.get("download_speed_limit", 0)),
            "system_resource_protection": bool(settings_db.get("system_resource_protection", True)),
            "speed_limit_status": speed_limit_status,
            "system_metrics": system_metrics,
            "max_concurrent_downloads": max_concurrent,
            "active_downloads_count": active_dl_count,
            "total_cloud_speed": total_cloud_spd,
            "total_local_speed": total_local_spd,
            "hide_last_download_name": bool(settings_db.get("hide_last_download_name", True)),
            "disk_status": disk_status,
        },
        headers={"Cache-Control": "no-store"},
    )


def _parse_exclude_keywords(raw: str) -> List[str]:
    """Découpe une liste de mots-clés (virgules, espaces, retours ligne) en jetons normalisés uniques."""
    seen = set()
    result: List[str] = []
    for part in re.split(r"[\s,;]+", (raw or "").strip()):
        kw = part.strip().lower()
        if kw and kw not in seen:
            seen.add(kw)
            result.append(kw)
    return result


def _file_matches_keywords(file_obj: Dict[str, Any], kw_list: List[str]) -> bool:
    """Vérifie si un fichier correspond à au moins un mot-clé sur name, path ou rel_path."""
    if not kw_list:
        return True
    candidates = [
        str(file_obj.get(field) or "").lower()
        for field in ("name", "path", "rel_path")
        if file_obj.get(field)
    ]
    if not candidates:
        return False
    return any(kw in text for kw in kw_list for text in candidates)


def _matches_status_filter(status_val: str, flt: str) -> bool:
    """Applique le filtre de statut de la modale pack de façon uniforme."""
    if flt == "all":
        return True
    if flt in ("skipped", "failed", "error"):
        return status_val in ("skipped", "error")
    return status_val == flt


@router.get("/api/queue/{item_hash}/files")
async def api_queue_item_files(
    item_hash: str,
    offset: int = 0,
    limit: int = 50,
    status_filter: str = "all",
    keywords: str = "",
):
    """Retourne la liste des fichiers d'un téléchargement dossier paginée par bloc et filtrable par statut et mots-clés."""
    h = item_hash.strip().lower()
    safe_limit = max(1, min(200, int(limit or 50)))
    safe_offset = max(0, int(offset or 0))
    flt = (status_filter or "all").strip().lower()
    kw_list = _parse_exclude_keywords(keywords)
    async with state_lock:
        item = torrents_db.get(h)
        if not item:
            return JSONResponse({"status": "error", "detail": "Élément introuvable"}, status_code=404)
        files = item.get("folder_files")
        if not isinstance(files, list):
            if item.get("mega_info") and isinstance(item["mega_info"].get("files"), list):
                files = [
                    {
                        "name": str(f.get("rel_path") or f"Fichier #{i + 1}"),
                        "size": int(f.get("size") or 0),
                        "status": "pending",
                    }
                    for i, f in enumerate(item["mega_info"]["files"])
                ]
            elif isinstance(item.get("ad_redirect_links"), list):
                files = [
                    {"name": f"Fichier #{i + 1}", "size": 0, "status": "pending"}
                    for i in range(len(item["ad_redirect_links"]))
                ]
            else:
                files = []
        total_all = len(files)
        summary = {
            "done": sum(1 for f in files if f.get("status") == "done"),
            "downloading": sum(1 for f in files if f.get("status") == "downloading"),
            "skipped": sum(1 for f in files if f.get("status") in ("skipped", "error")),
            "excluded": sum(1 for f in files if f.get("status") == "excluded"),
            "pending": sum(1 for f in files if f.get("status", "pending") == "pending"),
        }
        indexed_files = []
        for pos, f in enumerate(files):
            st_val = str(f.get("status") or "pending")
            if not _matches_status_filter(st_val, flt):
                continue
            if kw_list and not _file_matches_keywords(f, kw_list):
                continue
            indexed_files.append((pos + 1, f))

        total_filtered = len(indexed_files)
        protected_matches = (
            sum(1 for _, f in indexed_files if str(f.get("status") or "pending") in ("done", "downloading"))
            if kw_list
            else 0
        )
        slice_items = [
            {
                "index": orig_idx,
                "name": str(f.get("name") or f"Fichier #{orig_idx}"),
                "path": str(f.get("path") or ""),
                "rel_path": str(f.get("rel_path") or ""),
                "size": int(f.get("size") or 0),
                "status": str(f.get("status") or "pending"),
                "error": str(f.get("error") or ""),
            }
            for orig_idx, f in indexed_files[safe_offset : safe_offset + safe_limit]
        ]
        return JSONResponse(
            {
                "status": "ok",
                "hash": h,
                "name": item.get("name") or h,
                "total": total_filtered,
                "total_all": total_all,
                "status_filter": flt,
                "keywords": keywords,
                "protected_matches": protected_matches,
                "offset": safe_offset,
                "limit": safe_limit,
                "summary": summary,
                "files": slice_items,
                "folder_concurrent_files": max(1, min(10, int(settings_db.get("folder_concurrent_files", 3)))),
            }
        )


@router.post("/api/queue/{item_hash}/files/exclude")
async def api_queue_exclude_files(
    item_hash: str,
    indices: str = Form(""),
    extensions: str = Form(""),
    keywords: str = Form(""),
    status_filter: str = Form("all"),
    include_active: bool = Form(False),
    action: str = Form("exclude"),
):
    """Exclut (ou restaure) des fichiers d'un dossier DDL par index, extension ou mots-clés."""
    h = item_hash.strip().lower()
    target_status = "pending" if action.strip().lower() == "restore" else "excluded"
    flt = (status_filter or "all").strip().lower()

    idx_set = set()
    for part in (indices or "").split(","):
        p = part.strip()
        if p.isdigit():
            idx_set.add(int(p))

    ext_set = set()
    for part in (extensions or "").replace(";", ",").split(","):
        e = part.strip().lower().lstrip("*.")
        if e:
            ext_set.add(f".{e}")

    kw_list = _parse_exclude_keywords(keywords)

    if not idx_set and not ext_set and not kw_list:
        return JSONResponse({"status": "error", "detail": "Aucun fichier, extension ou mot-clé spécifié"}, status_code=400)

    changed = 0
    skipped_active = 0
    async with state_lock:
        item = torrents_db.get(h)
        if not item:
            return JSONResponse({"status": "error", "detail": "Élément introuvable"}, status_code=404)

        files = item.get("folder_files")
        if not isinstance(files, list):
            if item.get("mega_info") and isinstance(item["mega_info"].get("files"), list):
                files = [
                    {
                        "name": str(f.get("rel_path") or f"Fichier #{i + 1}"),
                        "size": int(f.get("size") or 0),
                        "status": "pending",
                    }
                    for i, f in enumerate(item["mega_info"]["files"])
                ]
            elif isinstance(item.get("ad_redirect_links"), list):
                files = [
                    {"name": f"Fichier #{i + 1}", "size": 0, "status": "pending"}
                    for i in range(len(item["ad_redirect_links"]))
                ]
            else:
                files = []
            item["folder_files"] = files

        for pos, f in enumerate(files):
            one_based = pos + 1
            fname = str(f.get("name") or "").lower()
            st_val = str(f.get("status") or "pending")
            match_idx = one_based in idx_set
            match_ext = any(fname.endswith(ext) for ext in ext_set) if ext_set else False
            match_kw = bool(kw_list and _matches_status_filter(st_val, flt) and _file_matches_keywords(f, kw_list))
            if match_idx or match_ext or match_kw:
                if target_status == "excluded":
                    if not (match_idx or match_ext) and not include_active and st_val in ("done", "downloading"):
                        skipped_active += 1
                        continue
                    if f.get("status") != "excluded":
                        f["status"] = "excluded"
                        changed += 1
                elif target_status == "pending" and f.get("status") == "excluded":
                    f["status"] = "pending"
                    changed += 1

        if changed:
            save_state()

    return JSONResponse({"status": "ok", "changed": changed, "skipped_active": skipped_active, "action": target_status})


@router.post("/api/queue/{item_hash}/conflict")
async def api_queue_resolve_conflict(
    request: Request,
    item_hash: str,
    action: Optional[str] = Form(None),
):
    """Résout un conflit de fichier existant (rename, skip, overwrite) sans bloquer le worker."""
    h = item_hash.strip().lower()
    act = (action or "").strip().lower()
    if not act:
        try:
            body = await request.json()
            if isinstance(body, dict):
                act = str(body.get("action") or "").strip().lower()
        except Exception:
            pass
    if act not in ("rename", "skip", "overwrite"):
        return JSONResponse(
            {"status": "error", "detail": "Action invalide (attendu : rename, skip, overwrite)"},
            status_code=400,
        )

    async with state_lock:
        item = torrents_db.get(h)
        if not item:
            return JSONResponse({"status": "error", "detail": "Élément introuvable"}, status_code=404)
        item["conflict_action"] = act
        item.pop("conflict_info", None)
        item["error_msg"] = ""
        item["state"] = "queued" if item.get("is_ddl") else "checkingDL"
        item["dlspeed"] = 0
        item["restart_nonce"] = int(item.get("restart_nonce") or 0) + 1
        save_state()
    wake_worker()
    logger.info(f"Conflit résolu pour [{h[:8]}] -> action='{act}'")
    return JSONResponse({"status": "ok", "hash": h, "action": act})


@router.post("/api/queue/{item_hash}/force-start")
async def api_queue_force_start(item_hash: str):
    """Force le démarrage immédiat d'un téléchargement en file d'attente sans respecter max_concurrent_downloads."""
    h = item_hash.strip().lower()
    now_ts = int(time.time())
    async with state_lock:
        item = torrents_db.get(h)
        if not item:
            return JSONResponse({"ok": False, "detail": "Élément introuvable"}, status_code=404)
        st = str(item.get("state") or "")
        if st in ("pausedUP", "stalledUP", "completed", "uploading"):
            return JSONResponse({"ok": False, "detail": "Téléchargement déjà terminé"}, status_code=400)
        if st == "copying" or (item.get("is_ddl") and st == "downloading"):
            return JSONResponse({"ok": False, "detail": "Téléchargement déjà en cours"}, status_code=400)
        if st in ("error", "conflict"):
            return JSONResponse(
                {"ok": False, "detail": f"Impossible de forcer le démarrage dans l'état '{st}'"},
                status_code=400,
            )
        if st == "pausedDL":
            if item.get("is_ddl"):
                has_res = bool(item.get("download_url") or item.get("is_mega") or item.get("is_ad_folder"))
                item["state"] = "queued" if has_res else "resolving"
            else:
                item["state"] = "checkingDL" if item.get("is_debrided") else "downloading"
            item["error_msg"] = ""
            item["dlspeed"] = 0
            item["ready_since"] = now_ts
            item["last_progress_ts"] = float(now_ts)
            item["metadata_since"] = now_ts
        item["force_start"] = True
        save_state()
    wake_worker()
    logger.info(f"Démarrage forcé demandé pour [{h[:8]}]")
    return JSONResponse({"ok": True, "hash": h, "force_start": True})


@router.post("/api/queue/speed-limit")
async def api_queue_speed_limit(
    limit_mb: Optional[float] = Form(None),
    system_resource_protection: Optional[str] = Form(None),
):
    """Met à jour immédiatement la limite globale de vitesse et/ou la protection des ressources système."""
    if limit_mb is None and system_resource_protection is None:
        return JSONResponse({"status": "error", "detail": "Paramètre manquant"}, status_code=400)
    async with state_lock:
        if limit_mb is not None:
            settings_db["download_speed_limit"] = max(0.0, round(float(limit_mb or 0.0), 2))
        if system_resource_protection is not None:
            settings_db["system_resource_protection"] = str(system_resource_protection).strip().lower() in (
                "1",
                "true",
                "on",
                "yes",
            )
        save_state()
        current_limit = float(settings_db.get("download_speed_limit", 0))
        current_res_prot = bool(settings_db.get("system_resource_protection", True))
    return JSONResponse(
        {
            "status": "ok",
            "download_speed_limit": current_limit,
            "system_resource_protection": current_res_prot,
        }
    )


@router.post("/api/queue/global-control")
async def api_queue_global_control(action: str = Form(...)):
    """Démarre, met en pause ou stoppe tous les téléchargements actifs/en attente."""
    act = (action or "").strip().lower()
    if act not in ("pause_all", "resume_all", "stop_all"):
        return JSONResponse({"status": "error", "detail": "Action invalide"}, status_code=400)
    now_ts = int(time.time())
    changed = 0
    async with state_lock:
        for _, it in torrents_db.items():
            st = it.get("state")
            if st in ("pausedUP", "stalledUP"):
                continue
            if act in ("pause_all", "stop_all"):
                if st != "pausedDL":
                    it["state"] = "pausedDL"
                    it["dlspeed"] = 0
                    it["retry_status"] = ""
                    it.pop("force_start", None)
                    if act == "stop_all":
                        it["eta"] = 0
                        it["restart_nonce"] = int(it.get("restart_nonce") or 0) + 1
                    changed += 1
            elif act == "resume_all" and st == "pausedDL":
                if it.get("is_ddl"):
                    has_res = bool(it.get("download_url") or it.get("is_mega") or it.get("is_ad_folder"))
                    it["state"] = "queued" if has_res else "resolving"
                else:
                    it["state"] = "downloading"
                it["error_msg"] = ""
                it["dlspeed"] = 0
                it["ready_since"] = now_ts
                it["last_progress_ts"] = float(now_ts)
                it["metadata_since"] = now_ts
                changed += 1
        if changed:
            save_state()
    return JSONResponse({"status": "ok", "action": act, "changed": changed})


@router.post("/api/queue/folder-concurrency")
async def api_queue_folder_concurrency(concurrency: int = Form(...)):
    """Met à jour le nombre de fichiers téléchargés en parallèle dans un dossier."""
    val = max(1, min(10, int(concurrency)))
    async with state_lock:
        settings_db["folder_concurrent_files"] = val
        save_state()
    return JSONResponse({"status": "ok", "folder_concurrent_files": val})


@router.post("/api/queue/force-sync")
async def api_force_sync():
    """Force une actualisation immédiate de tous les torrents auprès du débrideur et notifie les Arrs."""
    results: Dict[str, Any] = {
        "ok": True,
        "debrid_synced": 0,
        "arr_synced": [],
        "errors": [],
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        # 1. Vérification santé API Débrideur
        try:
            await check_alldebrid_api_health(client)
        except Exception as e:
            results["errors"].append(f"Debrid health: {e}")

        # 2. Interrogation directe AllDebrid pour tous les torrents actifs
        if settings_db.get("api_key"):
            try:
                async with state_lock:
                    active_items = [
                        (h, dict(item))
                        for h, item in torrents_db.items()
                        if item.get("state") not in ("pausedUP", "stalledUP", "pausedDL", "error")
                    ]
                tracked_ids = [
                    int(item["ad_id"])
                    for _, item in active_items
                    if item.get("ad_id") and str(item.get("ad_id")).isdigit()
                ]
                if tracked_ids:
                    statuses = await alldebrid_get_statuses(client, tracked_ids)
                    async with state_lock:
                        for info_hash, item in active_items:
                            ad_id = int(item.get("ad_id") or 0)
                            if ad_id in statuses:
                                ad_info = statuses[ad_id]
                                status_code = int(ad_info.get("statusCode", 0))
                                ad_filename = ad_info.get("filename") or item.get("name")
                                ad_size = int(ad_info.get("size") or item.get("size") or 0)
                                ad_status_str = str(ad_info.get("status") or "").strip()

                                if status_code == 4:
                                    if ad_filename and torrents_db[info_hash].get("name") != ad_filename:
                                        torrents_db[info_hash]["name"] = ad_filename
                                        _update_auto_subfolder_on_rename(torrents_db[info_hash], ad_filename)
                                    else:
                                        torrents_db[info_hash]["name"] = ad_filename
                                    torrents_db[info_hash]["size"] = ad_size
                                    torrents_db[info_hash]["progress"] = 0.99
                                    torrents_db[info_hash]["is_debrided"] = True
                                    torrents_db[info_hash]["cloud_status"] = "Débridé"
                                    if torrents_db[info_hash].get("state") not in ("copying", "pausedUP", "stalledUP"):
                                        torrents_db[info_hash]["state"] = "checkingDL"
                                else:
                                    downloaded = int(ad_info.get("downloaded") or 0)
                                    progress = (downloaded / ad_size) if ad_size > 0 else 0.1
                                    seeders = int(ad_info.get("seeders") or 0)
                                    cloud_speed = int(ad_info.get("downloadSpeed") or 0)
                                    if ad_filename and torrents_db[info_hash].get("name") != ad_filename:
                                        torrents_db[info_hash]["name"] = ad_filename
                                        _update_auto_subfolder_on_rename(torrents_db[info_hash], ad_filename)
                                    else:
                                        torrents_db[info_hash]["name"] = ad_filename
                                    torrents_db[info_hash]["size"] = ad_size
                                    torrents_db[info_hash]["progress"] = min(0.99, round(progress, 4))
                                    torrents_db[info_hash]["is_debrided"] = False
                                    torrents_db[info_hash]["seeders"] = seeders
                                    torrents_db[info_hash]["cloud_speed"] = cloud_speed
                                    torrents_db[info_hash]["cloud_status"] = ad_status_str or "Téléchargement cloud"
                        save_state()
                    results["debrid_synced"] = len(statuses)
            except Exception as exc:
                logger.warning(f"Erreur force_sync debrid: {exc}")
                results["errors"].append(f"Debrid: {exc}")

        # 3. Notification aux applications *Arr configurées (Radarr, Sonarr, Whisparr...)
        arr_instances = get_arr_instances()
        for inst in arr_instances:
            arr_name = inst.get("name") or inst.get("type", "arr").capitalize()
            arr_url = inst.get("url", "").rstrip("/")
            arr_key = inst.get("api_key", "").strip()
            if arr_key and arr_url:
                clean_url = arr_url.rstrip("/")
                try:
                    r = await client.post(
                        f"{clean_url}/api/v3/command",
                        headers={"X-Api-Key": arr_key},
                        json={"name": "RefreshMonitoredDownloads"},
                        timeout=3.5,
                    )
                    if r.status_code in (200, 201):
                        results["arr_synced"].append(arr_name)
                    else:
                        results["errors"].append(f"{arr_name}: HTTP {r.status_code}")
                except Exception as arr_err:
                    results["errors"].append(f"{arr_name}: {str(arr_err)}")

    # 4. Invalidation cache FUSE rclone & réveil immédiat du worker
    mount_dir = Path(str(settings_db.get("rclone_mount_dir") or "/mnt/alldebrid/magnets"))
    try:
        if mount_dir.exists():
            entries = await asyncio.to_thread(os.listdir, mount_dir)
            results["rclone_entries"] = len(entries)
    except OSError as exc:
        results["errors"].append(f"rclone: {exc}")

    wake_worker()
    return JSONResponse(results)


@router.post("/api/torrents/upload")
async def api_upload_torrent(
    magnet: Optional[str] = Form(None),
    category: Optional[str] = Form("torrent-direct"),
    transfer_mode: Optional[str] = Form("auto"),
    save_path: Optional[str] = Form(None),
    dest_dir: Optional[str] = Form(None),
    torrent_files: Optional[List[UploadFile]] = File(None),
    torrent_file: Optional[UploadFile] = File(None),
    ddl_links: Optional[str] = Form(None),
    ddl_password: Optional[str] = Form(None),
    ddl_destination: Optional[str] = Form(None),
    ddl_remember_default: Optional[str] = Form(None),
    subfolder_mode: Optional[str] = Form(None),
    subfolder_custom: Optional[str] = Form(None),
):
    api_key = settings_db.get("api_key", "").strip()
    if not api_key:
        return JSONResponse(
            {"status": "error", "message": "Clé API non configurée dans les paramètres."},
            status_code=400,
        )

    cat = (category or "torrent-direct").strip()
    cfg_mode, configured_dir = resolve_service(cat)
    mode = cfg_mode
    if transfer_mode in ("download", "symlink"):
        mode = transfer_mode
    raw_custom_dest = (save_path or dest_dir or "").strip()
    if raw_custom_dest:
        try:
            save_dir = _validate_custom_dest_path(raw_custom_dest, configured_dir)
        except ValueError as exc:
            return JSONResponse({"status": "error", "message": str(exc)}, status_code=400)
    else:
        save_dir = configured_dir
    save_dir.mkdir(parents=True, exist_ok=True)

    sub_mode = (subfolder_mode or settings_db.get("default_subfolder_mode", "none")).strip().lower()
    if sub_mode not in ("none", "auto", "manual"):
        sub_mode = "none"
    clean_custom = sanitize_filename(subfolder_custom.strip()) if subfolder_custom else ""
    if sub_mode == "manual" and not clean_custom:
        clean_custom = sanitize_filename(settings_db.get("default_subfolder_custom", "").strip())

    magnet_list: List[str] = []
    if magnet:
        for line in magnet.splitlines():
            line_str = line.strip()
            if line_str:
                magnet_list.append(line_str)

    files_to_process: List[UploadFile] = []
    if torrent_files:
        files_to_process.extend([f for f in torrent_files if f and f.filename])
    if torrent_file and torrent_file.filename:
        if torrent_file not in files_to_process:
            files_to_process.append(torrent_file)

    ddl_list: List[str] = []
    if ddl_links:
        for line in ddl_links.splitlines():
            line_str = line.strip()
            if line_str and not line_str.startswith("#"):
                ddl_list.append(line_str)

    if not magnet_list and not files_to_process and not ddl_list:
        return JSONResponse(
            {"status": "error", "message": "Veuillez fournir un lien magnet, des liens DDL ou sélectionner un fichier .torrent."},
            status_code=400,
        )

    added_items: List[Dict[str, Any]] = []
    errors: List[str] = []

    if ddl_list:
        if ddl_destination and ddl_destination.strip():
            try:
                ddl_save_dir = _validate_custom_dest_path(ddl_destination.strip())
            except ValueError as exc:
                return JSONResponse({"status": "error", "message": str(exc)}, status_code=400)
        else:
            ddl_save_dir = get_ddl_download_dir()
        ddl_save_dir.mkdir(parents=True, exist_ok=True)

        if str(ddl_remember_default).lower() in ("true", "1", "on"):
            async with state_lock:
                set_ddl_download_dir(ddl_save_dir)
                save_state()
            logger.info(f"Nouveau dossier DDL par défaut retenu : {ddl_save_dir}")

        now_ts = int(time.time())
        async with state_lock:
            for raw_url in ddl_list:
                info_hash = hashlib.sha1(raw_url.encode("utf-8")).hexdigest()
                raw_fname = Path(raw_url.split("?")[0]).name or "fichier_ddl"
                clean_item_name = sanitize_filename(raw_fname) or "fichier_ddl"

                effective_ddl_dir, sub_resolved = resolve_effective_save_dir(
                    ddl_save_dir, clean_item_name, sub_mode, clean_custom, exclude_hash=info_hash
                )

                torrents_db[info_hash] = {
                    "hash": info_hash,
                    "ad_id": "DDL",
                    "name": clean_item_name,
                    "category": cat,
                    "transfer_mode": "download",
                    "save_path": str(effective_ddl_dir),
                    "content_path": str(effective_ddl_dir / clean_item_name),
                    "linked_paths": [],
                    "size": 0,
                    "progress": 0.0,
                    "state": "resolving",
                    "added_on": now_ts,
                    "completion_on": -1,
                    "deleted_on_ad": False,
                    "missing_count": 0,
                    "is_ddl": True,
                    "original_url": raw_url,
                    "password": (ddl_password or "").strip(),
                    "download_url": "",
                    "error_msg": "",
                    "is_debrided": False,
                    "debrid_cached": False,
                    "seeders": 0,
                    "cloud_status": "En attente de débridage",
                    "subfolder_mode": sub_mode,
                    "custom_subfolder": clean_custom,
                    "subfolder_resolved": sub_resolved,
                }
                added_items.append({"hash": info_hash, "name": raw_fname, "type": "ddl"})
            save_state()
        logger.info(f"{len(ddl_list)} lien(s) DDL ajouté(s) (dest={ddl_save_dir}).")

    async with httpx.AsyncClient() as client:
        for raw_url in magnet_list:
            try:
                info_hash, parsed_name = parse_magnet_uri(raw_url)
                ad_data = await alldebrid_upload_magnet(client, raw_url)
                ad_id = ad_data.get("id")
                if str(ad_id).isdigit():
                    ad_id = int(ad_id)
                ad_name = ad_data.get("name") or parsed_name
                real_hash = str(ad_data.get("hash") or "").strip().lower()
                if real_hash:
                    info_hash = real_hash

                torrent_mag_uri = raw_url
                async with state_lock:
                    effective_save_dir, sub_resolved = resolve_effective_save_dir(
                        save_dir, ad_name, sub_mode, clean_custom, exclude_hash=info_hash
                    )
                    torrents_db[info_hash] = {
                        "hash": info_hash,
                        "ad_id": ad_id,
                        "name": ad_name,
                        "magnet_uri": torrent_mag_uri,
                        "category": cat,
                        "transfer_mode": mode,
                        "save_path": str(effective_save_dir),
                        "content_path": str(effective_save_dir / sanitize_filename(ad_name)),
                        "linked_paths": [],
                        "size": int(ad_data.get("size") or 0),
                        "progress": 0.0,
                        "state": "downloading",
                        "added_on": int(time.time()),
                        "completion_on": -1,
                        "deleted_on_ad": False,
                        "error_msg": "",
                        "is_debrided": bool(ad_data.get("ready", False)),
                        "debrid_cached": bool(ad_data.get("ready", False)),
                        "seeders": 0,
                        "cloud_status": "Débridé (Cache)" if ad_data.get("ready") else "En attente débridage",
                        "subfolder_mode": sub_mode,
                        "custom_subfolder": clean_custom,
                        "subfolder_resolved": sub_resolved,
                    }
                    save_state()
                logger.info(f"Magnet ajouté manuellement [{cat} | {mode} -> {effective_save_dir}] ID={ad_id} ({info_hash[:8]}) : {ad_name}")
                added_items.append({"name": ad_name, "hash": info_hash, "id": str(ad_id)})
            except Exception as exc:
                logger.error(f"Erreur upload magnet manuel ({raw_url[:40]}...) : {exc}")
                errors.append(f"Magnet: {exc}")

        for up_file in files_to_process:
            try:
                raw_bytes = await up_file.read()
                if not raw_bytes:
                    continue
                info_hash, parsed_name = parse_torrent_bytes(raw_bytes)
                filename = up_file.filename or f"{info_hash}.torrent"
                ad_data = await alldebrid_upload_file(client, filename, raw_bytes)
                ad_id = ad_data.get("id")
                if str(ad_id).isdigit():
                    ad_id = int(ad_id)
                ad_name = ad_data.get("name") or parsed_name
                real_hash = str(ad_data.get("hash") or "").strip().lower()
                if real_hash:
                    info_hash = real_hash

                parsed_files = parse_torrent_files(raw_bytes)
                synthetic_magnet = f"magnet:?xt=urn:btih:{info_hash}&dn={ad_name}"
                async with state_lock:
                    effective_save_dir, sub_resolved = resolve_effective_save_dir(
                        save_dir, ad_name, sub_mode, clean_custom, exclude_hash=info_hash
                    )
                    entry_dict: Dict[str, Any] = {
                        "hash": info_hash,
                        "ad_id": ad_id,
                        "name": ad_name,
                        "magnet_uri": synthetic_magnet,
                        "category": cat,
                        "transfer_mode": mode,
                        "save_path": str(effective_save_dir),
                        "content_path": str(effective_save_dir / sanitize_filename(ad_name)),
                        "linked_paths": [],
                        "size": int(ad_data.get("size") or 0),
                        "progress": 0.0,
                        "state": "downloading",
                        "added_on": int(time.time()),
                        "completion_on": -1,
                        "deleted_on_ad": False,
                        "error_msg": "",
                        "is_debrided": bool(ad_data.get("ready", False)),
                        "debrid_cached": bool(ad_data.get("ready", False)),
                        "seeders": 0,
                        "cloud_status": "Débridé (Cache)" if ad_data.get("ready") else "En attente débridage",
                        "subfolder_mode": sub_mode,
                        "custom_subfolder": clean_custom,
                        "subfolder_resolved": sub_resolved,
                    }
                    if len(parsed_files) > 1:
                        entry_dict["folder_files"] = parsed_files
                    torrents_db[info_hash] = entry_dict
                    save_state()
                logger.info(f"Fichier .torrent ajouté manuellement [{cat} | {mode} -> {effective_save_dir}] ID={ad_id} ({info_hash[:8]}) : {ad_name}")
                added_items.append({"name": ad_name, "hash": info_hash, "id": str(ad_id)})
            except Exception as exc:
                logger.error(f"Erreur upload .torrent manuel ({up_file.filename}) : {exc}")
                errors.append(f"{up_file.filename}: {exc}")

    if not added_items and errors:
        return JSONResponse(
            {"status": "error", "message": "; ".join(errors)},
            status_code=400,
        )

    return JSONResponse(
        {
            "status": "success",
            "count": len(added_items),
            "items": added_items,
            "errors": errors if errors else [],
        }
    )


@router.post("/api/ddl/upload")
async def api_upload_ddl(
    links: str = Form(...),
    password: Optional[str] = Form(None),
    category: Optional[str] = Form("torrent-direct"),
    destination: Optional[str] = Form(None),
    remember_default: Optional[str] = Form(None),
    subfolder_mode: Optional[str] = Form(None),
    subfolder_custom: Optional[str] = Form(None),
):
    api_key = settings_db.get("api_key", "").strip()
    if not api_key:
        return JSONResponse(
            {"status": "error", "message": "Clé API non configurée dans les paramètres."},
            status_code=400,
        )

    cat = (category or "torrent-direct").strip()
    _, configured_dir = resolve_service(cat)
    if destination and destination.strip():
        try:
            save_dir = _validate_custom_dest_path(destination.strip(), configured_dir)
        except ValueError as exc:
            return JSONResponse({"status": "error", "message": str(exc)}, status_code=400)
    else:
        save_dir = get_ddl_download_dir()
    save_dir.mkdir(parents=True, exist_ok=True)

    sub_mode = (subfolder_mode or settings_db.get("default_subfolder_mode", "none")).strip().lower()
    if sub_mode not in ("none", "auto", "manual"):
        sub_mode = "none"
    clean_custom = sanitize_filename(subfolder_custom.strip()) if subfolder_custom else ""
    if sub_mode == "manual" and not clean_custom:
        clean_custom = sanitize_filename(settings_db.get("default_subfolder_custom", "").strip())

    if str(remember_default).lower() in ("true", "1", "on"):
        async with state_lock:
            set_ddl_download_dir(save_dir)
            save_state()
        logger.info(f"Nouveau dossier DDL par défaut retenu : {save_dir}")

    ddl_list: List[str] = []
    for line in (links or "").splitlines():
        line_str = line.strip()
        if line_str and not line_str.startswith("#"):
            ddl_list.append(line_str)

    if not ddl_list:
        return JSONResponse(
            {"status": "error", "message": "Veuillez fournir au moins un lien direct à débrider."},
            status_code=400,
        )

    added_items: List[Dict[str, Any]] = []
    now_ts = int(time.time())
    async with state_lock:
        for raw_url in ddl_list:
            info_hash = hashlib.sha1(raw_url.encode("utf-8")).hexdigest()
            from app.mega import parse_mega_url
            mega_p = parse_mega_url(raw_url)
            if mega_p:
                raw_fname = f"mega.nz ({mega_p['id']})"
            else:
                raw_fname = Path(raw_url.split("?")[0]).name or "fichier_ddl"
            clean_item_name = sanitize_filename(raw_fname) or "fichier_ddl"

            effective_save_dir, sub_resolved = resolve_effective_save_dir(
                save_dir, clean_item_name, sub_mode, clean_custom, exclude_hash=info_hash
            )

            prev_nonce = int((torrents_db.get(info_hash) or {}).get("restart_nonce") or 0)
            torrents_db[info_hash] = {
                "hash": info_hash,
                "ad_id": "DDL",
                "name": clean_item_name,
                "category": cat,
                "transfer_mode": "download",
                "save_path": str(effective_save_dir),
                "content_path": str(effective_save_dir / clean_item_name),
                "linked_paths": [],
                "size": 0,
                "progress": 0.0,
                "state": "resolving",
                "added_on": now_ts,
                "completion_on": -1,
                "deleted_on_ad": False,
                "missing_count": 0,
                "is_ddl": True,
                "original_url": raw_url,
                "password": (password or "").strip(),
                "download_url": "",
                "error_msg": "",
                "subfolder_mode": sub_mode,
                "custom_subfolder": clean_custom,
                "subfolder_resolved": sub_resolved,
                "restart_nonce": prev_nonce + 1,
            }
            added_items.append({"hash": info_hash, "name": raw_fname, "type": "ddl"})
        save_state()

    logger.info(f"{len(added_items)} lien(s) DDL ajouté(s) (cat={cat}).")
    return JSONResponse(
        {
            "status": "ok",
            "added": len(added_items),
            "items": added_items,
            "message": f"{len(added_items)} lien(s) DDL ajouté(s) avec succès !",
        }
    )


@router.api_route("/share-target", methods=["GET", "POST", "HEAD"])
async def pwa_share_target(
    request: Request,
    title: Optional[str] = Form(None),
    text: Optional[str] = Form(None),
    url: Optional[str] = Form(None),
    torrent_file: Optional[UploadFile] = File(None),
):
    """Réception native des partages Android (menu Partager) et Protocol Handlers magnet."""
    raw_text = f"{url or ''} {text or ''} {title or ''}".strip()
    if request.method == "GET" or not raw_text:
        q = dict(request.query_params)
        raw_text += f" {q.get('url', '')} {q.get('text', '')} {q.get('magnet', '')}".strip()

    cat = "torrent-direct"
    cfg_mode, configured_dir = resolve_service(cat)
    save_dir = configured_dir
    save_dir.mkdir(parents=True, exist_ok=True)
    added_name = ""

    # 1. Fichier .torrent partagé
    if torrent_file and torrent_file.filename:
        try:
            raw_bytes = await torrent_file.read()
            if raw_bytes:
                info_hash, parsed_name = parse_torrent_bytes(raw_bytes)
                filename = torrent_file.filename or f"{info_hash}.torrent"
                async with httpx.AsyncClient() as client:
                    ad_data = await alldebrid_upload_file(client, filename, raw_bytes)
                ad_id = ad_data.get("id")
                if str(ad_id).isdigit():
                    ad_id = int(ad_id)
                ad_name = ad_data.get("name") or parsed_name
                real_hash = str(ad_data.get("hash") or "").strip().lower()
                if real_hash:
                    info_hash = real_hash
                async with state_lock:
                    torrents_db[info_hash] = {
                        "hash": info_hash,
                        "ad_id": ad_id,
                        "name": ad_name,
                        "magnet_uri": "",
                        "category": cat,
                        "transfer_mode": cfg_mode,
                        "save_path": str(save_dir),
                        "content_path": str(save_dir / sanitize_filename(ad_name)),
                        "linked_paths": [],
                        "size": int(ad_data.get("size") or 0),
                        "progress": 0.0,
                        "state": "downloading",
                        "added_on": int(time.time()),
                        "completion_on": -1,
                        "deleted_on_ad": False,
                        "error_msg": "",
                        "is_debrided": bool(ad_data.get("ready", False)),
                        "debrid_cached": bool(ad_data.get("ready", False)),
                        "seeders": 0,
                        "cloud_status": "Débridé (Cache)" if ad_data.get("ready") else "En attente débridage",
                    }
                    save_state()
                added_name = ad_name
                logger.info(f"[PWA Share] Fichier .torrent ajouté : {ad_name}")
        except Exception as exc:
            logger.error(f"[PWA Share] Erreur upload .torrent : {exc}")

    # 2. Magnets extraits du texte
    if not added_name:
        magnets = re.findall(r"(magnet:\?[^\s\"'<>]+)", raw_text, re.IGNORECASE)
        if magnets:
            for mag in magnets:
                try:
                    info_hash, parsed_name = parse_magnet_uri(mag)
                    async with httpx.AsyncClient() as client:
                        ad_data = await alldebrid_upload_magnet(client, mag)
                    ad_id = ad_data.get("id")
                    if str(ad_id).isdigit():
                        ad_id = int(ad_id)
                    ad_name = ad_data.get("name") or parsed_name
                    real_hash = str(ad_data.get("hash") or "").strip().lower()
                    if real_hash:
                        info_hash = real_hash
                    async with state_lock:
                        torrents_db[info_hash] = {
                            "hash": info_hash,
                            "ad_id": ad_id,
                            "name": ad_name,
                            "magnet_uri": mag,
                            "category": cat,
                            "transfer_mode": cfg_mode,
                            "save_path": str(save_dir),
                            "content_path": str(save_dir / sanitize_filename(ad_name)),
                            "linked_paths": [],
                            "size": int(ad_data.get("size") or 0),
                            "progress": 0.0,
                            "state": "downloading",
                            "added_on": int(time.time()),
                            "completion_on": -1,
                            "deleted_on_ad": False,
                            "error_msg": "",
                            "is_debrided": bool(ad_data.get("ready", False)),
                            "debrid_cached": bool(ad_data.get("ready", False)),
                            "seeders": 0,
                            "cloud_status": "Débridé (Cache)" if ad_data.get("ready") else "En attente débridage",
                        }
                        save_state()
                    added_name = ad_name
                    logger.info(f"[PWA Share] Magnet ajouté : {ad_name}")
                except Exception as exc:
                    logger.error(f"[PWA Share] Erreur upload magnet : {exc}")

    # 3. Liens HTTP DDL extraits du texte
    if not added_name:
        urls = re.findall(r"(https?://[^\s\"'<>]+)", raw_text, re.IGNORECASE)
        if urls:
            ddl_save_dir = get_ddl_download_dir()
            ddl_save_dir.mkdir(parents=True, exist_ok=True)
            now_ts = int(time.time())
            for u in urls:
                info_hash = hashlib.sha1(u.encode("utf-8")).hexdigest()
                raw_fname = Path(u.split("?")[0]).name or "fichier_ddl"
                async with state_lock:
                    torrents_db[info_hash] = {
                        "hash": info_hash,
                        "ad_id": "DDL",
                        "name": sanitize_filename(raw_fname) or "fichier_ddl",
                        "category": cat,
                        "transfer_mode": "download",
                        "save_path": str(ddl_save_dir),
                        "content_path": str(ddl_save_dir / sanitize_filename(raw_fname)),
                        "linked_paths": [],
                        "size": 0,
                        "progress": 0.0,
                        "state": "resolving",
                        "added_on": now_ts,
                        "completion_on": -1,
                        "deleted_on_ad": False,
                        "missing_count": 0,
                        "is_ddl": True,
                        "original_url": u,
                        "password": "",
                        "download_url": "",
                        "error_msg": "",
                    }
                    save_state()
                added_name = raw_fname
                logger.info(f"[PWA Share] Lien DDL ajouté : {raw_fname}")

    redirect_url = "/"
    if added_name:
        redirect_url = f"/?shared=1&name={urllib.parse.quote(added_name)}"

    return RedirectResponse(url=redirect_url, status_code=303)


@router.post("/api/test")
async def test_api_connection(
    provider: str = Form("alldebrid"),
    api_key: str = Form(""),
    api_base: str = Form(""),
    agent: str = Form("OmniSym-Billou"),
    rclone_mount_dir: str = Form("/mnt/alldebrid/magnets"),
    rclone_rc_url: str = Form("http://127.0.0.1:5572"),
):
    mount_path = Path(rclone_mount_dir.strip() or "/mnt/alldebrid/magnets")

    if mount_path.exists() and mount_path.is_dir():
        try:
            nb_items = len(list(mount_path.iterdir()))
            mount_status = f"Montage rclone OK ({nb_items} élément(s) détecté(s))"
        except Exception as exc:
            mount_status = f"Montage rclone illisible ({exc})"
    else:
        mount_status = f"Dossier rclone introuvable ({mount_path})"

    if rclone_rc_url.strip():
        try:
            async with httpx.AsyncClient(timeout=1.5) as client:
                r_rc = await client.post(
                    f"{rclone_rc_url.strip().rstrip('/')}/vfs/refresh",
                    json={"dir": "magnets", "recursive": "false"},
                )
                if r_rc.status_code == 200:
                    mount_status += " • RC VFS actif"
        except Exception:
            pass

    prov_inst = get_provider(provider)
    resolved_base = api_base.strip() or prov_inst.default_api_base

    async with httpx.AsyncClient() as client:
        health = await prov_inst.check_health(client, api_key=api_key, api_base=resolved_base, agent=agent)

    if health["ok"]:
        return JSONResponse(
            {
                "ok": True,
                "message": f"Connexion {prov_inst.display_name} réussie — {health['detail']} | {mount_status}",
            }
        )
    return JSONResponse(
        {
            "ok": False,
            "message": f"Échec {prov_inst.display_name} : {health['detail']} | {mount_status}",
        }
    )


@router.post("/api/settings/test-telegram")
async def test_telegram_connection(
    bot_token: str = Form(""),
    chat_id: str = Form(""),
):
    from app.notifications import notifier
    res = await notifier.test_notification(bot_token=bot_token, chat_id=chat_id)
    return JSONResponse(res)


@router.post("/api/settings/test-arr")
async def test_arr_connections(
    arr_types: Optional[List[str]] = Form(None),
    arr_names: Optional[List[str]] = Form(None),
    arr_urls: Optional[List[str]] = Form(None),
    arr_api_keys: Optional[List[str]] = Form(None),
):
    targets: List[Dict[str, str]] = []
    if arr_types and arr_names:
        urls_safe = arr_urls or []
        keys_safe = arr_api_keys or []
        for idx, (a_type, a_name) in enumerate(zip(arr_types, arr_names)):
            targets.append({
                "type": a_type.strip().lower(),
                "name": a_name.strip(),
                "url": urls_safe[idx].strip().rstrip("/") if idx < len(urls_safe) else "",
                "api_key": keys_safe[idx].strip() if idx < len(keys_safe) else "",
            })
    if not targets:
        targets = get_arr_instances()

    if not targets:
        return JSONResponse({
            "all_ok": False,
            "message": "Aucune instance *arr configurée à tester.",
            "results": [],
        })

    results = []
    async with httpx.AsyncClient(timeout=8.0) as client:
        for t in targets:
            name = t.get("name") or t.get("type", "arr").capitalize()
            t_type = t.get("type", "radarr").lower()
            url = t.get("url", "").rstrip("/")
            key = t.get("api_key", "").strip()

            if not url:
                results.append({
                    "name": name,
                    "type": t_type,
                    "ok": False,
                    "code": "missing_url",
                    "message": "URL non renseignée",
                })
                continue

            if not key:
                results.append({
                    "name": name,
                    "type": t_type,
                    "ok": False,
                    "code": "missing_key",
                    "message": "Clé API non renseignée",
                })
                continue

            endpoints_to_try = [
                f"{url}/api/v3/system/status",
                f"{url}/api/v1/system/status",
                f"{url}/api/system/status",
            ]
            success = False
            last_err = ""
            err_code = "not_found"
            for ep in endpoints_to_try:
                try:
                    r = await client.get(ep, headers={"X-Api-Key": key})
                    if r.status_code == 200:
                        data = r.json()
                        app_name = data.get("appName") or name
                        version = data.get("version") or ""
                        msg = f"Connecté à {app_name} (v{version})" if version else f"Connecté à {app_name}"
                        results.append({
                            "name": name,
                            "type": t_type,
                            "ok": True,
                            "code": "connected",
                            "app_name": app_name,
                            "version": version,
                            "url": url,
                            "message": msg,
                        })
                        success = True
                        break
                    elif r.status_code in (401, 403):
                        err_code = "invalid_key"
                        last_err = "Clé API invalide ou non autorisée (HTTP 401/403)"
                        break
                    elif r.status_code == 404:
                        continue
                    else:
                        err_code = "net_error"
                        last_err = f"Réponse inattendue (HTTP {r.status_code})"
                except httpx.ConnectError:
                    err_code = "conn_refused"
                    last_err = f"Connexion refusée sur {url} (vérifiez l'URL ou le port)"
                    break
                except httpx.TimeoutException:
                    err_code = "timeout"
                    last_err = f"Timeout dépassé (> 8s) sur {url}"
                    break
                except Exception as exc:
                    err_code = "net_error"
                    last_err = f"Erreur de communication : {str(exc)}"
                    break

            if not success:
                results.append({
                    "name": name,
                    "type": t_type,
                    "ok": False,
                    "code": err_code,
                    "url": url,
                    "detail": last_err,
                    "message": last_err or "Endpoint d'état introuvable",
                })

    all_ok = all(r["ok"] for r in results) if results else False
    return JSONResponse({
        "all_ok": all_ok,
        "results": results,
    })


@router.post("/api/settings")
async def update_settings(
    provider: str = Form("alldebrid"),
    api_key: str = Form(""),
    api_base: str = Form(""),
    agent: str = Form("OmniSym-Billou"),
    rclone_mount_dir: str = Form("/mnt/alldebrid/magnets"),
    rclone_rc_url: str = Form("http://127.0.0.1:5572"),
    download_base_dir: str = Form("/mnt/virtual/Medias/DL"),
    poll_interval: float = Form(3.0),
    mount_timeout: int = Form(60),
    stalled_timeout: int = Form(900),
    magnet_timeout: int = Form(300),
    fail_uncached: Optional[str] = Form(None),
    auto_research_dead_links: Optional[str] = Form(None),
    auto_clean_import: Optional[str] = Form(None),
    delete_on_provider: Optional[str] = Form(None),
    delete_on_dl_complete: Optional[str] = Form(None),
    download_speed_limit: float = Form(0.0),
    max_concurrent_downloads: int = Form(3),
    system_resource_protection: Optional[str] = Form(None),
    throttle_cpu_threshold: int = Form(0),
    disk_free_threshold_gb: Optional[float] = Form(20.0),
    ddl_download_dir: Optional[str] = Form(None),
    hide_last_download_name: Optional[str] = Form(None),
    check_updates_enabled: Optional[str] = Form(None),
    enable_queue_tab: Optional[str] = Form(None),
    enable_ddl_tab: Optional[str] = Form(None),
    enable_finder_tab: Optional[str] = Form(None),
    enable_wanted_tab: Optional[str] = Form(None),
    wanted_default_instance: Optional[str] = Form("all"),
    finder_default_search_mode: Optional[str] = Form("torrent"),
    finder_site_filter: Optional[str] = Form(None),
    finder_rss_feeds: Optional[str] = Form(None),
    finder_torrent_sources: Optional[str] = Form(None),
    finder_region: Optional[str] = Form(None),
    finder_safesearch: Optional[str] = Form(None),
    finder_max_results: Optional[int] = Form(None),
    finder_max_scrape: Optional[int] = Form(None),
    finder_min_sim: Optional[int] = Form(None),
    finder_timeout: Optional[int] = Form(None),
    finder_verify_links: Optional[str] = Form(None),
    finder_engines: Optional[List[str]] = Form(None),
    auto_scan_interval: Optional[int] = Form(60),
    enable_scanner_tab: Optional[str] = Form(None),
    allowed_exts: str = Form(""),
    ignored_exts: str = Form(""),
    username: str = Form(""),
    password: str = Form(""),
    ui_language: str = Form("fr"),
    ui_theme: str = Form("dark"),
    ui_menu_layout: str = Form("top"),
    media_scan_paths: List[str] = Form(default=[]),
    radarr_url: str = Form(""),
    radarr_api_key: str = Form(""),
    sonarr_url: str = Form(""),
    sonarr_api_key: str = Form(""),
    whisparr_url: str = Form(""),
    whisparr_api_key: str = Form(""),
    arr_types: Optional[List[str]] = Form(None),
    arr_names: Optional[List[str]] = Form(None),
    arr_urls: Optional[List[str]] = Form(None),
    arr_api_keys: Optional[List[str]] = Form(None),
    telegram_enabled: Optional[str] = Form(None),
    telegram_bot_token: str = Form(""),
    telegram_chat_id: str = Form(""),
    omnisym_public_url: str = Form(""),
    telegram_notify_scan_start: Optional[str] = Form(None),
    telegram_notify_scan_complete: Optional[str] = Form(None),
    telegram_notify_dead_link: Optional[str] = Form(None),
    telegram_notify_download_complete: Optional[str] = Form(None),
    telegram_notify_progress: Optional[str] = Form(None),
    telegram_notify_clean_dead: Optional[str] = Form(None),
    telegram_notify_error: Optional[str] = Form(None),
    telegram_notify_disk_space: Optional[str] = Form(None),
    service_names: Optional[List[str]] = Form(None),
    service_modes_list: Optional[List[str]] = Form(None),
    service_subpaths: Optional[List[str]] = Form(None),
    onboarding_completed: Optional[str] = Form(None),
    default_subfolder_mode: str = Form("none"),
    default_subfolder_custom: str = Form(""),
):
    new_services: Dict[str, Dict[str, str]] = {}
    if service_names and service_modes_list:
        subpaths_safe = service_subpaths or []
        for idx, (s_name, s_mode) in enumerate(zip(service_names, service_modes_list)):
            clean_name = sanitize_filename(s_name.strip())
            if clean_name:
                raw_sub = subpaths_safe[idx].strip() if idx < len(subpaths_safe) else ""
                new_services[clean_name] = {
                    "mode": "download" if s_mode == "download" else "symlink",
                    "subpath": raw_sub or clean_name,
                }

    new_arr_instances: List[Dict[str, str]] = []
    if arr_types and arr_names:
        urls_safe = arr_urls or []
        keys_safe = arr_api_keys or []
        for idx, (a_type, a_name) in enumerate(zip(arr_types, arr_names)):
            c_type = a_type.strip().lower()
            c_name = a_name.strip()
            c_url = urls_safe[idx].strip().rstrip("/") if idx < len(urls_safe) else ""
            c_key = keys_safe[idx].strip() if idx < len(keys_safe) else ""
            if c_type and c_name and c_url:
                new_arr_instances.append({
                    "type": c_type,
                    "name": c_name,
                    "url": c_url,
                    "api_key": c_key,
                })

    clean_lang = ui_language.strip().lower()
    if clean_lang not in ("fr", "en"):
        clean_lang = "fr"

    clean_theme = ui_theme.strip().lower()
    if clean_theme not in ("dark", "light"):
        clean_theme = "dark"

    clean_menu_layout = ui_menu_layout.strip().lower()
    if clean_menu_layout not in ("top", "side"):
        clean_menu_layout = "top"

    clean_prov = normalize_provider_name(provider)
    prov_obj = get_provider(clean_prov)

    async with state_lock:
        settings_db["provider"] = clean_prov
        settings_db["api_key"] = api_key.strip()
        settings_db["api_base"] = api_base.strip().rstrip("/") or prov_obj.default_api_base
        settings_db["agent"] = agent.strip() or "OmniSym-Billou"
        settings_db["rclone_mount_dir"] = rclone_mount_dir.strip() or "/mnt/alldebrid/magnets"
        settings_db["rclone_rc_url"] = rclone_rc_url.strip() or "http://127.0.0.1:5572"
        settings_db["download_base_dir"] = download_base_dir.strip() or "/mnt/virtual/Medias/DL"
        settings_db["poll_interval"] = max(1.5, float(poll_interval))
        settings_db["mount_timeout"] = max(5, int(mount_timeout))
        settings_db["stalled_timeout"] = max(0, int(stalled_timeout))
        settings_db["magnet_timeout"] = max(0, int(magnet_timeout))
        settings_db["fail_uncached"] = fail_uncached == "on"
        settings_db["auto_research_dead_links"] = auto_research_dead_links == "on"
        settings_db["auto_clean_import"] = auto_clean_import == "on"
        settings_db["delete_on_provider"] = delete_on_provider == "on"
        settings_db["delete_on_dl_complete"] = delete_on_dl_complete == "on"
        settings_db["download_speed_limit"] = max(0.0, float(download_speed_limit))
        settings_db["max_concurrent_downloads"] = max(1, int(max_concurrent_downloads))
        settings_db["system_resource_protection"] = system_resource_protection == "on"
        settings_db["throttle_cpu_threshold"] = max(0, min(95, int(throttle_cpu_threshold)))
        try:
            settings_db["disk_free_threshold_gb"] = 20.0 if disk_free_threshold_gb is None else max(0.0, float(disk_free_threshold_gb))
        except (ValueError, TypeError):
            settings_db["disk_free_threshold_gb"] = 20.0
        _DISK_UI_CACHE["ts"] = 0.0
        settings_db["hide_last_download_name"] = hide_last_download_name == "on"
        settings_db["check_updates_enabled"] = check_updates_enabled == "on"
        settings_db["allowed_exts"] = allowed_exts.strip() or DEFAULT_SETTINGS["allowed_exts"]
        settings_db["ignored_exts"] = (
            ignored_exts.strip() if ignored_exts is not None else DEFAULT_SETTINGS.get("ignored_exts", "")
        )
        settings_db["username"] = username.strip()
        settings_db["password"] = password.strip()
        settings_db["ui_language"] = clean_lang
        settings_db["ui_theme"] = clean_theme
        settings_db["ui_menu_layout"] = clean_menu_layout
        parsed_paths = []
        for p in media_scan_paths:
            for sub in p.split(","):
                sub = sub.strip()
                if sub and sub not in parsed_paths:
                    parsed_paths.append(sub)
        if parsed_paths:
            settings_db["media_scan_paths"] = ",".join(parsed_paths)
        if arr_types is not None:
            settings_db["arr_instances"] = new_arr_instances
            first_radarr = next((x for x in new_arr_instances if x["type"] == "radarr"), None)
            first_sonarr = next((x for x in new_arr_instances if x["type"] == "sonarr"), None)
            first_whisparr = next((x for x in new_arr_instances if x["type"] == "whisparr"), None)
            settings_db["radarr_url"] = first_radarr["url"] if first_radarr else radarr_url.strip() or "http://127.0.0.1:7878"
            settings_db["radarr_api_key"] = first_radarr["api_key"] if first_radarr else radarr_api_key.strip()
            settings_db["sonarr_url"] = first_sonarr["url"] if first_sonarr else sonarr_url.strip() or "http://127.0.0.1:8989"
            settings_db["sonarr_api_key"] = first_sonarr["api_key"] if first_sonarr else sonarr_api_key.strip()
            settings_db["whisparr_url"] = first_whisparr["url"] if first_whisparr else whisparr_url.strip() or "http://127.0.0.1:6969"
            settings_db["whisparr_api_key"] = first_whisparr["api_key"] if first_whisparr else whisparr_api_key.strip()
        else:
            settings_db["radarr_url"] = radarr_url.strip() or "http://127.0.0.1:7878"
            settings_db["radarr_api_key"] = radarr_api_key.strip()
            settings_db["sonarr_url"] = sonarr_url.strip() or "http://127.0.0.1:8989"
            settings_db["sonarr_api_key"] = sonarr_api_key.strip()
            settings_db["whisparr_url"] = whisparr_url.strip() or "http://127.0.0.1:6969"
            settings_db["whisparr_api_key"] = whisparr_api_key.strip()
        if ddl_download_dir and ddl_download_dir.strip():
            set_ddl_download_dir(Path(ddl_download_dir.strip()))
        else:
            settings_db["ddl_download_dir"] = str(get_ddl_download_dir())
        clean_sub_mode = default_subfolder_mode.strip().lower()
        if clean_sub_mode not in ("none", "auto", "manual"):
            clean_sub_mode = "none"
        settings_db["default_subfolder_mode"] = clean_sub_mode
        settings_db["default_subfolder_custom"] = sanitize_filename(default_subfolder_custom.strip())
        # Visibilité des onglets
        q_tab = enable_queue_tab == "on"
        d_tab = enable_ddl_tab == "on"
        f_tab = enable_finder_tab == "on"
        w_tab = enable_wanted_tab == "on"
        s_tab = enable_scanner_tab == "on"
        if not (q_tab or d_tab or f_tab or w_tab or s_tab):
            q_tab = True
        settings_db["enable_queue_tab"] = q_tab
        settings_db["enable_ddl_tab"] = d_tab
        settings_db["enable_finder_tab"] = f_tab
        settings_db["enable_wanted_tab"] = w_tab
        settings_db["wanted_default_instance"] = (wanted_default_instance or "all").strip()
        f_mode = (finder_default_search_mode or "torrent").strip().lower()
        if f_mode not in ("torrent", "hoster", "both"):
            f_mode = "torrent"
        settings_db["finder_default_search_mode"] = f_mode
        try:
            from app.finder import load_finder_config, save_finder_config
            f_cfg = load_finder_config()
            f_cfg["search_mode"] = f_mode
            if finder_site_filter is not None:
                f_cfg["site_filter"] = finder_site_filter.strip()
            if finder_rss_feeds is not None:
                f_cfg["rss_feeds"] = finder_rss_feeds.strip()
            if finder_torrent_sources is not None:
                f_cfg["torrent_sources"] = finder_torrent_sources.strip()
            if finder_region:
                f_cfg["region"] = finder_region.strip()
            if finder_safesearch:
                f_cfg["safesearch"] = finder_safesearch.strip()
            if finder_max_results is not None:
                f_cfg["max_results"] = int(finder_max_results)
            if finder_max_scrape is not None:
                f_cfg["max_pages_to_scrape"] = int(finder_max_scrape)
            if finder_min_sim is not None:
                f_cfg["min_similarity"] = int(finder_min_sim)
            if finder_timeout is not None:
                f_cfg["timeout"] = int(finder_timeout)
            f_cfg["verify_links"] = (finder_verify_links == "on")
            if finder_engines is not None:
                f_cfg["engines"] = [e for e in finder_engines if e]
            save_finder_config(f_cfg)
        except Exception as e_f:
            logger.debug(f"Web: erreur maj finder_config: {e_f}")
        settings_db["enable_scanner_tab"] = s_tab
        try:
            settings_db["auto_scan_interval"] = 60 if auto_scan_interval is None else max(0, int(auto_scan_interval))
        except (ValueError, TypeError):
            settings_db["auto_scan_interval"] = 60
        settings_db["telegram_enabled"] = telegram_enabled == "on"
        settings_db["telegram_bot_token"] = telegram_bot_token.strip()
        settings_db["telegram_chat_id"] = telegram_chat_id.strip()
        clean_pub_url = omnisym_public_url.strip().rstrip("/")
        settings_db["omnisym_public_url"] = clean_pub_url if clean_pub_url.lower().startswith(("http://", "https://")) else ""
        settings_db["telegram_notify_scan_start"] = telegram_notify_scan_start == "on"
        settings_db["telegram_notify_scan_complete"] = telegram_notify_scan_complete == "on"
        settings_db["telegram_notify_dead_link"] = telegram_notify_dead_link == "on"
        settings_db["telegram_notify_download_complete"] = telegram_notify_download_complete == "on"
        settings_db["telegram_notify_progress"] = telegram_notify_progress == "on"
        settings_db["telegram_notify_clean_dead"] = telegram_notify_clean_dead == "on"
        settings_db["telegram_notify_error"] = telegram_notify_error == "on"
        settings_db["telegram_notify_disk_space"] = telegram_notify_disk_space == "on"
        if onboarding_completed == "on":
            settings_db["onboarding_completed"] = True
        settings_db["services"] = new_services
        rebuild_categories()
        save_state()

    async with httpx.AsyncClient() as client:
        await check_alldebrid_api_health(client, provider_name=clean_prov)

    logger.info(f"Paramètres mis à jour via l'interface web (fournisseur={clean_prov}, {len(new_services)} service(s), langue={clean_lang}, thème={clean_theme}).")
    return RedirectResponse(url="/?saved=1", status_code=303)


@router.post("/api/settings/onboarding-complete")
async def complete_onboarding():
    async with state_lock:
        settings_db["onboarding_completed"] = True
        save_state()
    return JSONResponse({"ok": True, "message": "Onboarding terminé"})


@router.post("/api/settings/reset")
async def reset_settings():
    async with state_lock:
        settings_db.clear()
        for k, v in DEFAULT_SETTINGS.items():
            if k == "services":
                settings_db["services"] = {k2: dict(v2) for k2, v2 in DEFAULT_SERVICES.items()}
            elif isinstance(v, dict):
                settings_db[k] = dict(v)
            elif isinstance(v, list):
                settings_db[k] = list(v)
            else:
                settings_db[k] = v
        settings_db["onboarding_completed"] = False
        rebuild_categories()
        save_state()
    logger.info("Paramètres réinitialisés aux valeurs d'usine et onboarding réactivé.")
    return JSONResponse({"ok": True, "message": "Paramètres réinitialisés avec succès"})


@router.get("/", response_class=HTMLResponse)
async def web_dashboard(request: Request, saved: Optional[str] = None):
    try:
        from app.notifications import notifier
        notifier.set_detected_web_base_url(str(request.base_url).rstrip("/"))
    except Exception:
        pass
    rows = []
    service_rows = []
    arr_instance_rows = []
    scan_path_rows = []
    services_options = []
    active_dl_count = 0
    active_sym_count = 0

    async with state_lock:
        s = dict(settings_db)
        health = dict(api_health)
        svcs = dict(get_services_config())

        for svc_name, svc_cfg in svcs.items():
            svc_mode = svc_cfg.get("mode", "symlink")
            svc_sub = svc_cfg.get("subpath") or svc_name
            sel_sym = "selected" if svc_mode != "download" else ""
            sel_dl = "selected" if svc_mode == "download" else ""
            service_rows.append(
                f'<div class="svc-row">'
                f'<input type="text" name="service_names" value="{html.escape(svc_name)}" placeholder="Catégorie" required>'
                f'<select name="service_modes_list">'
                f'<option value="symlink" {sel_sym} data-i18n="opt_mode_symlink">Symlink (instantané)</option>'
                f'<option value="download" {sel_dl} data-i18n="opt_mode_download">Téléchargement réel (copie locale)</option>'
                f'</select>'
                f'<input type="text" name="service_subpaths" value="{html.escape(svc_sub)}" placeholder="Sous-dossier dans DL" data-edited="1">'
                f'<button type="button" class="btn-del" onclick="this.parentElement.remove()" data-i18n="btn_remove">Retirer</button>'
                f'</div>'
            )
            is_direct = svc_name in ("torrent-direct", "direct")
            sel_opt = "selected" if is_direct else ""
            mode_lbl = "DL réel" if svc_mode == "download" else "Symlink"
            display_name = "Torrent Direct" if is_direct else svc_name
            services_options.append(
                f'<option value="{html.escape(svc_name)}" data-mode="{svc_mode}" data-subpath="{html.escape(svc_sub)}" {sel_opt}>{html.escape(display_name)} ({mode_lbl})</option>'
            )

        scan_paths_raw = s.get("media_scan_paths", "")
        scan_paths_list = [p.strip() for p in scan_paths_raw.split(",") if p.strip()]
        if not scan_paths_list:
            scan_paths_list = ["/mnt/virtual/Medias/Films", "/mnt/virtual/Medias/Series"]
        for p in scan_paths_list:
            scan_path_rows.append(
                f'<div class="scan-path-row">'
                f'<input type="text" name="media_scan_paths" value="{html.escape(p)}" placeholder="Ex: /mnt/virtual/Medias/Films" style="flex:1;" required>'
                f'<button type="button" class="btn-del" onclick="this.parentElement.remove()" style="padding:7px 12px;" title="Supprimer">✕</button>'
                f'</div>'
            )

        for inst in get_arr_instances():
            a_type = inst.get("type", "radarr").lower()
            a_name = inst.get("name") or a_type.capitalize()
            a_url = inst.get("url", "")
            a_key = inst.get("api_key", "")
            sel_radarr = "selected" if a_type == "radarr" else ""
            sel_sonarr = "selected" if a_type == "sonarr" else ""
            sel_whisparr = "selected" if a_type == "whisparr" else ""
            sel_lidarr = "selected" if a_type == "lidarr" else ""
            sel_readarr = "selected" if a_type == "readarr" else ""
            arr_instance_rows.append(
                f'<div class="arr-row">'
                f'<select name="arr_types" onchange="onArrTypeChange(this)">'
                f'<option value="radarr" {sel_radarr}>🎬 Radarr</option>'
                f'<option value="sonarr" {sel_sonarr}>📺 Sonarr</option>'
                f'<option value="whisparr" {sel_whisparr}>🔞 Whisparr</option>'
                f'<option value="lidarr" {sel_lidarr}>🎵 Lidarr</option>'
                f'<option value="readarr" {sel_readarr}>📚 Readarr</option>'
                f'</select>'
                f'<input type="text" name="arr_names" value="{html.escape(a_name)}" placeholder="Nom de l\'instance" required data-edited="1">'
                f'<input type="text" name="arr_urls" value="{html.escape(a_url)}" placeholder="http://127.0.0.1:7878" required data-edited="1">'
                f'<input type="password" name="arr_api_keys" value="{html.escape(a_key)}" placeholder="Clé API">'
                f'<button type="button" class="btn-del" onclick="this.parentElement.remove()" style="padding:7px 10px;" title="Retirer">✕</button>'
                f'</div>'
            )

        arr_inst_list = get_arr_instances()
        arr_names_clean = []
        for inst in arr_inst_list:
            n = (inst.get("name") or inst.get("type", "arr")).strip()
            if n and n not in arr_names_clean:
                arr_names_clean.append(n)
        arr_services_str = ", ".join(arr_names_clean) if arr_names_clean else "aucun service configuré"

        cur_wanted_def = s.get("wanted_default_instance", "all").strip().lower()
        sel_all = "selected" if cur_wanted_def in ("all", "*", "") else ""
        wanted_def_options = [f'<option value="all" {sel_all}>🌐 Toutes les instances</option>']
        for inst in arr_inst_list:
            iname = inst.get("name") or inst.get("type", "arr").capitalize()
            itype = inst.get("type", "arr").lower()
            icon = "🎬" if itype == "radarr" else ("📺" if itype == "sonarr" else ("🔞" if itype == "whisparr" else ("🎵" if itype == "lidarr" else "📚")))
            is_sel = "selected" if cur_wanted_def == iname.strip().lower() or cur_wanted_def == itype else ""
            wanted_def_options.append(f'<option value="{html.escape(iname)}" {is_sel}>{icon} {html.escape(iname)} ({itype})</option>')

        from app.finder import AVAILABLE_ENGINES, load_finder_config
        try:
            f_cfg = load_finder_config()
        except Exception:
            f_cfg = {}

        cur_finder_mode = s.get("finder_default_search_mode") or f_cfg.get("search_mode", "torrent")
        if cur_finder_mode not in ("torrent", "hoster", "both"):
            cur_finder_mode = "torrent"

        finder_mode_labels = [
            ("torrent", "🧲 Magnets &amp; Torrents (Deep)", "opt_finder_mode_torrent"),
            ("hoster", "🔗 Liens DDL (site:)", "opt_finder_mode_hoster"),
            ("both", "⚡ Tout (Torrent + DDL)", "opt_finder_mode_both"),
        ]
        finder_mode_options = []
        for val, label, i18n_key in finder_mode_labels:
            sel_str = "selected" if cur_finder_mode == val else ""
            finder_mode_options.append(
                f'<option value="{val}" {sel_str} data-i18n="{i18n_key}">{label}</option>'
            )

        active_engines = set(f_cfg.get("engines", ["brave", "yandex", "yahoo", "lite"]))
        engine_chips = []
        for eng_id, eng_label in AVAILABLE_ENGINES:
            chk = "checked" if eng_id in active_engines else ""
            engine_chips.append(
                f'<label class="engine-chip"><input type="checkbox" name="finder_engines" value="{eng_id}" {chk}> <span>{eng_label}</span></label>'
            )
        finder_engines_html = "\n".join(engine_chips)

        try:
            raw_scan_int = s.get("auto_scan_interval", 60)
            cur_auto_scan_interval = max(0, int(60 if raw_scan_int is None else raw_scan_int))
        except (ValueError, TypeError):
            cur_auto_scan_interval = 60

        try:
            raw_disk_thresh = s.get("disk_free_threshold_gb", 20.0)
            cur_disk_thresh_val = max(0.0, float(20.0 if raw_disk_thresh is None else raw_disk_thresh))
            cur_disk_thresh_str = str(int(cur_disk_thresh_val)) if cur_disk_thresh_val.is_integer() else f"{cur_disk_thresh_val:g}"
        except (ValueError, TypeError):
            cur_disk_thresh_str = "20"

        def format_size_py(b: int) -> str:
            if b <= 0:
                return "0 o"
            val = float(b)
            for unit in ["o", "Ko", "Mo", "Go", "To"]:
                if val < 1024.0:
                    return f"{val:.2f} {unit}"
                val /= 1024.0
            return f"{val:.2f} Po"

        items_sorted = sorted(torrents_db.items(), key=lambda kv: kv[1].get("added_on", 0), reverse=True)
        for h, item in items_sorted:
            pct = int(float(item.get("progress", 0)) * 100)
            state = item.get("state", "downloading")
            err = item.get("error_msg", "")
            mode = item.get("transfer_mode") or resolve_service(item.get("category", ""))[0]

            if state in ("downloading", "checkingDL", "copying"):
                if mode == "download":
                    active_dl_count += 1
                else:
                    active_sym_count += 1

            save_path_txt = html.escape(str(item.get("save_path") or ""))
            mode_badge = (
                '<span class="tag dl">DL réel</span>'
                if mode == "download"
                else '<span class="tag sym">Symlink</span>'
            )

            if state in ("pausedUP", "stalledUP"):
                badge_cls = "ok"
                state_txt = f"Terminé ({pct}%)"
            elif state == "pausedDL":
                badge_cls = "pause"
                state_txt = f"En pause ({pct}%)"
            elif state == "error":
                badge_cls = "err"
                state_txt = f"Erreur — {html.escape(err)}"
            elif state == "checkingDL":
                badge_cls = "run"
                ret_st = item.get("retry_status")
                state_txt = html.escape(ret_st) if ret_st else f"Montage rclone ({pct}%)"
            elif state == "copying":
                badge_cls = "run"
                state_txt = f"Copie locale ({pct}%)"
            else:
                badge_cls = "run"
                state_txt = f"{state} ({pct}%)"

            short_id = html.escape(h[:8])
            full_id = html.escape(h)
            ad_id = html.escape(str(item.get("ad_id", "-")))
            name_esc = html.escape(str(item.get("name", h)))
            cat_esc = html.escape(str(item.get("category", "")))

            pause_btn = (
                f'<button class="btn-sec" onclick="batchAction(\'resume\', [\'{full_id}\'])">Reprendre</button>'
                if state == "pausedDL"
                else f'<button class="btn-warn" onclick="batchAction(\'pause\', [\'{full_id}\'])">Pause</button>'
            )

            is_deb = bool(
                item.get("is_debrided")
                or state in ("copying", "checkingDL", "pausedUP", "stalledUP")
                or item.get("is_ddl")
            )
            is_cached = bool(item.get("debrid_cached", False))

            if is_deb:
                if is_cached:
                    debrid_badge = '<span class="tag debrid-cache" title="Fichier déjà présent sur les serveurs Debrid (Instantané)">⚡ Déjà débridé (Cache)</span>'
                else:
                    debrid_badge = '<span class="tag debrid-ready" title="Fichier débridé et disponible sur le cloud">⚡ Débridé</span>'
            else:
                seeders_cnt = int(item.get("seeders") or 0)
                seeders_txt = f" • {seeders_cnt} src" if seeders_cnt > 0 else ""
                debrid_badge = f'<span class="tag debrid-pending" title="Fichier en cours de téléchargement chez le fournisseur (non débridé)">⏳ Non débridé{seeders_txt}</span>'

            total_b = int(item.get("size") or 0)
            prog_f = max(0.0, min(1.0, float(item.get("progress") or 0.0)))
            downloaded_b = int(total_b * prog_f)

            size_badge_ssr = (
                f'<span class="tag-size" style="font-size:10.5px;padding:1px 5px;border-radius:4px;background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.1);color:#c9d1d9;">{format_size_py(total_b)}</span>'
                if total_b > 0
                else ""
            )

            if state in ("pausedUP", "stalledUP"):
                final_sz = format_size_py(total_b) if total_b > 0 else "--"
                size_prog_ssr = f'<div class="queue-size-info" style="margin-top:3px;font-size:11px;"><div class="queue-size-line" style="display:inline-flex;align-items:center;gap:4px;font-size:11px;color:#3fb950;font-weight:500;"><span>💾</span> <span>{final_sz}</span></div></div>'
            elif state == "copying" or (state == "downloading" and (mode == "download" or not is_deb)):
                dl_sz = format_size_py(downloaded_b) if total_b > 0 else "--"
                tot_sz = format_size_py(total_b) if total_b > 0 else "--"
                size_prog_ssr = f'<div class="queue-size-info" style="margin-top:3px;font-size:11px;"><div class="queue-size-line" style="display:inline-flex;align-items:center;gap:4px;font-size:11px;color:#58a6ff;font-weight:500;"><span>📥</span> <span>{dl_sz} / {tot_sz} ({pct}%)</span></div></div>'
            elif state == "pausedDL":
                dl_sz = format_size_py(downloaded_b) if total_b > 0 else "--"
                tot_sz = format_size_py(total_b) if total_b > 0 else "--"
                size_prog_ssr = f'<div class="queue-size-info" style="margin-top:3px;font-size:11px;"><div class="queue-size-line" style="display:inline-flex;align-items:center;gap:4px;font-size:11px;color:#d29922;font-weight:500;"><span>⏸️</span> <span>{dl_sz} / {tot_sz} ({pct}%)</span></div></div>'
            elif state == "error":
                tot_sz = format_size_py(total_b) if total_b > 0 else "--"
                size_prog_ssr = f'<div class="queue-size-info" style="margin-top:3px;font-size:11px;"><div class="queue-size-line" style="display:inline-flex;align-items:center;gap:4px;font-size:11px;color:#f85149;font-weight:500;"><span>⚠️</span> <span>{tot_sz}</span></div></div>'
            else:
                tot_sz = format_size_py(total_b) if total_b > 0 else "--"
                size_prog_ssr = f'<div class="queue-size-info" style="margin-top:3px;font-size:11px;"><div class="queue-size-line" style="display:inline-flex;align-items:center;gap:4px;font-size:11px;color:#8b949e;"><span>📦</span> <span>{tot_sz}</span></div></div>'

            rows.append(
                f'<tr>'
                f'<td class="col-chk"><input type="checkbox" class="row-chk" value="{full_id}" onchange="updateSelection()"></td>'
                f'<td class="mono col-id"><div>#{ad_id}</div><small title="{full_id}" onclick="copyId(\'{full_id}\')" style="cursor:pointer;color:#8b949e">{short_id} 📋</small></td>'
                f'<td class="col-name"><div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;"><span style="font-weight:500;">{name_esc}</span> {size_badge_ssr}</div><div style="color:#8b949e;font-size:11px;margin-top:2px;">{save_path_txt}</div></td>'
                f'<td class="col-cat"><span class="tag">{cat_esc}</span> {mode_badge}</td>'
                f'<td class="col-status">'
                f'<div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:4px;">'
                f'<span class="badge {badge_cls}">{state_txt}</span>'
                f'{debrid_badge}'
                f'</div>'
                f'<div class="pbar"><div class="pbar-fill {badge_cls}" style="width:{pct}%"></div></div>'
                f'{size_prog_ssr}'
                f'</td>'
                f'<td class="actions col-actions">'
                f'<button class="btn-sec" onclick="batchAction(\'retry\', [\'{full_id}\'])">Relancer</button> '
                f'{pause_btn} '
                f'<button class="btn-del" onclick="openDeleteModal([\'{full_id}\'])">Supprimer</button>'
                f'</td></tr>'
            )

    api_ok = bool(health.get("ok"))
    raw_label = health.get("label") or ("API : OK" if api_ok else "Échec Test API")
    if api_ok and raw_label == "Test API OK":
        base_label = "API: OK" if (s.get("ui_language") or "fr") == "en" else "API : OK"
    else:
        base_label = raw_label
    api_detail = html.escape(str(health.get("detail") or ""))

    if active_dl_count > 0:
        orb_cls = "dl"
        api_label = f"DL en cours ({active_dl_count}) — {base_label}"
    elif active_sym_count > 0:
        orb_cls = "sym"
        api_label = f"Symlink en cours ({active_sym_count}) — {base_label}"
    elif api_ok:
        orb_cls = "ok"
        api_label = base_label
    else:
        orb_cls = "err"
        api_label = base_label

    table_body = "".join(rows) or "<tr><td colspan='6' style='color:#8b949e;text-align:center'>Aucun torrent en file</td></tr>"
    banner = "<div class='alert' data-i18n='alert_saved'>Paramètres enregistrés et appliqués immédiatement.</div>" if saved else ""

    template_file = TEMPLATES_DIR / "index.html"
    raw_template = template_file.read_text(encoding="utf-8")

    ui_lang = s.get("ui_language") or "fr"
    ui_theme = s.get("ui_theme") or "dark"
    if ui_theme not in ("dark", "light"):
        ui_theme = "dark"
    ui_menu_layout = s.get("ui_menu_layout") or "top"
    if ui_menu_layout not in ("top", "side"):
        ui_menu_layout = "top"
    onboarding_auto = "false" if s.get("onboarding_completed", False) else "true"
    current_prov = normalize_provider_name(s.get("provider", "alldebrid"))
    prov_meta = SUPPORTED_PROVIDERS.get(current_prov, SUPPORTED_PROVIDERS["alldebrid"])

    detected_cores = os.cpu_count() or 4
    auto_cpu_pct = get_auto_cpu_threshold()
    curr_cpu_thresh = int(s.get("throttle_cpu_threshold", 0))

    prov_options = []
    for pid, pdata in SUPPORTED_PROVIDERS.items():
        is_sel = "selected" if pid == current_prov else ""
        prov_options.append(f'<option value="{pid}" {is_sel}>{pdata["name"]}</option>')

    page = (
        raw_template.replace("__BANNER__", banner)
        .replace("__APP_VERSION__", APP_VERSION)
        .replace("__GITHUB_URL__", GITHUB_URL)
        .replace("https://github.com/billouetaudrey/omnisym", GITHUB_URL)
        .replace("v2.18.1", f"v{APP_VERSION}")
        .replace("__ORB_CLS__", orb_cls)
        .replace("__API_LABEL__", html.escape(api_label))
        .replace("__API_DETAIL__", api_detail)
        .replace("__PROVIDER__", current_prov)
        .replace("__PROVIDER_NAME__", html.escape(prov_meta["name"]))
        .replace("__PROVIDER_OPTIONS__", "".join(prov_options))
        .replace("__KEY_LABEL__", html.escape(prov_meta["key_label"]))
        .replace("__KEY_HINT__", html.escape(prov_meta["key_hint"]))
        .replace("__RCLONE_MOUNT_DIR__", html.escape(s["rclone_mount_dir"]))
        .replace("__RCLONE_RC_URL__", html.escape(str(s.get("rclone_rc_url", "http://127.0.0.1:5572"))))
        .replace("__DOWNLOAD_BASE_DIR__", html.escape(s["download_base_dir"]))
        .replace("__DOWNLOAD_SPEED_LIMIT__", str(s.get("download_speed_limit", 0)))
        .replace("__MAX_CONCURRENT_DOWNLOADS__", str(s.get("max_concurrent_downloads", 3)))
        .replace("__CHECKED_RESOURCE_PROT__", "checked" if s.get("system_resource_protection", True) else "")
        .replace("__RES_PROT_ACTIVE_CLS__", "is-active" if s.get("system_resource_protection", True) else "is-off")
        .replace("__RES_PROT_ARIA__", "true" if s.get("system_resource_protection", True) else "false")
        .replace("__RES_PROT_STATE_LABEL__", "ON" if s.get("system_resource_protection", True) else "OFF")
        .replace("__DETECTED_CPU_CORES__", str(detected_cores))
        .replace("__AUTO_CPU_PCT__", str(auto_cpu_pct))
        .replace("__SELECTED_CPU_AUTO__", "selected" if curr_cpu_thresh == 0 else "")
        .replace("__SELECTED_CPU_50__", "selected" if curr_cpu_thresh == 50 else "")
        .replace("__SELECTED_CPU_60__", "selected" if curr_cpu_thresh == 60 else "")
        .replace("__SELECTED_CPU_65__", "selected" if curr_cpu_thresh == 65 else "")
        .replace("__SELECTED_CPU_70__", "selected" if curr_cpu_thresh == 70 else "")
        .replace("__SELECTED_CPU_75__", "selected" if curr_cpu_thresh == 75 else "")
        .replace("__SELECTED_CPU_80__", "selected" if curr_cpu_thresh == 80 else "")
        .replace("__SELECTED_CPU_90__", "selected" if curr_cpu_thresh == 90 else "")
        .replace("__CHECKED_HIDE_LAST_DL_NAME__", "checked" if s.get("hide_last_download_name", True) else "")
        .replace("__CHECKED_CHECK_UPDATES__", "checked" if s.get("check_updates_enabled", True) else "")
        .replace("__CHECK_UPDATES_ENABLED_JS__", "true" if s.get("check_updates_enabled", True) else "false")
        .replace("__TABLE_BODY__", table_body)
        .replace("__SERVICE_ROWS__", "".join(service_rows))
        .replace("__ARR_INSTANCE_ROWS__", "".join(arr_instance_rows))
        .replace("__SERVICES_OPTIONS__", "".join(services_options))
        .replace("__SCAN_PATH_ROWS__", "".join(scan_path_rows))
        .replace("__API_KEY__", html.escape(s["api_key"]))
        .replace("__AGENT__", html.escape(s["agent"]))
        .replace("__POLL_INTERVAL__", str(s["poll_interval"]))
        .replace("__MOUNT_TIMEOUT__", str(s["mount_timeout"]))
        .replace("__STALLED_TIMEOUT__", str(s.get("stalled_timeout", 900)))
        .replace("__MAGNET_TIMEOUT__", str(s.get("magnet_timeout", 300)))
        .replace("__CHECKED_FAIL_UNCACHED__", "checked" if s.get("fail_uncached") else "")
        .replace("__USERNAME__", html.escape(s["username"]))
        .replace("__PASSWORD__", html.escape(s["password"]))
        .replace("__UI_LANGUAGE__", html.escape(ui_lang))
        .replace("__UI_THEME__", html.escape(ui_theme))
        .replace("__UI_MENU_LAYOUT__", html.escape(ui_menu_layout))
        .replace("__ONBOARDING_AUTO_OPEN__", onboarding_auto)
        .replace("__SELECTED_THEME_DARK__", "selected" if ui_theme == "dark" else "")
        .replace("__SELECTED_THEME_LIGHT__", "selected" if ui_theme == "light" else "")
        .replace("__SELECTED_MENU_TOP__", "selected" if ui_menu_layout == "top" else "")
        .replace("__SELECTED_MENU_SIDE__", "selected" if ui_menu_layout == "side" else "")
        .replace("__SELECTED_LANG_FR__", "selected" if ui_lang == "fr" else "")
        .replace("__SELECTED_LANG_EN__", "selected" if ui_lang == "en" else "")
        .replace("__ALLOWED_EXTS__", html.escape(s["allowed_exts"]))
        .replace("__IGNORED_EXTS__", html.escape(s.get("ignored_exts", "")))
        .replace("__API_BASE__", html.escape(s["api_base"]))
        .replace("__MEDIA_SCAN_PATHS__", html.escape(s.get("media_scan_paths", "")))
        .replace("__RADARR_URL__", html.escape(s.get("radarr_url", "http://127.0.0.1:7878")))
        .replace("__RADARR_API_KEY__", html.escape(s.get("radarr_api_key", "")))
        .replace("__SONARR_URL__", html.escape(s.get("sonarr_url", "http://127.0.0.1:8989")))
        .replace("__SONARR_API_KEY__", html.escape(s.get("sonarr_api_key", "")))
        .replace("__WHISPARR_URL__", html.escape(s.get("whisparr_url", "http://127.0.0.1:6969")))
        .replace("__WHISPARR_API_KEY__", html.escape(s.get("whisparr_api_key", "")))
        .replace("__DDL_DOWNLOAD_DIR__", html.escape(str(get_ddl_download_dir())))
        .replace("__DEFAULT_SUBFOLDER_MODE__", html.escape(str(s.get("default_subfolder_mode", "none"))))
        .replace("__DEFAULT_SUBFOLDER_CUSTOM__", html.escape(str(s.get("default_subfolder_custom", ""))))
        .replace("__SELECTED_SUBFOLDER_NONE__", "selected" if s.get("default_subfolder_mode", "none") == "none" else "")
        .replace("__SELECTED_SUBFOLDER_AUTO__", "selected" if s.get("default_subfolder_mode") == "auto" else "")
        .replace("__SELECTED_SUBFOLDER_MANUAL__", "selected" if s.get("default_subfolder_mode") == "manual" else "")
        .replace("__CHECKED_QUEUE_TAB__", "checked" if s.get("enable_queue_tab", True) else "")
        .replace("__QUEUE_TAB_DISPLAY__", "" if s.get("enable_queue_tab", True) else "display:none;")
        .replace("__CHECKED_DDL_TAB__", "checked" if s.get("enable_ddl_tab", False) else "")
        .replace("__DDL_TAB_DISPLAY__", "" if s.get("enable_ddl_tab", False) else "display:none;")
        .replace("__CHECKED_FINDER_TAB__", "checked" if s.get("enable_finder_tab", True) else "")
        .replace("__FINDER_TAB_DISPLAY__", "" if s.get("enable_finder_tab", True) else "display:none;")
        .replace("__CHECKED_WANTED_TAB__", "checked" if s.get("enable_wanted_tab", True) else "")
        .replace("__WANTED_TAB_DISPLAY__", "" if s.get("enable_wanted_tab", True) else "display:none;")
        .replace("__WANTED_DEFAULT_INSTANCE_OPTIONS__", "".join(wanted_def_options))
        .replace("__WANTED_INSTANCE_FILTER_OPTIONS__", "".join(wanted_def_options))
        .replace("__FINDER_SEARCH_MODE_OPTIONS__", "".join(finder_mode_options))
        .replace("__FINDER_DEFAULT_SEARCH_MODE_OPTIONS__", "".join(finder_mode_options))
        .replace("__FINDER_ENGINES_CHECKBOXES__", finder_engines_html)
        .replace("__FINDER_CFG_SITE_FILTER__", html.escape(str(f_cfg.get("site_filter", "rapidgator.net"))))
        .replace("__FINDER_CFG_RSS_FEEDS__", html.escape(str(f_cfg.get("rss_feeds", ""))))
        .replace("__FINDER_CFG_TORRENT_SOURCES__", html.escape(str(f_cfg.get("torrent_sources", ""))))
        .replace("__FINDER_CFG_REGION_FR_SELECTED__", "selected" if f_cfg.get("region", "fr-fr") == "fr-fr" else "")
        .replace("__FINDER_CFG_REGION_US_SELECTED__", "selected" if f_cfg.get("region") == "us-en" else "")
        .replace("__FINDER_CFG_SAFESEARCH_OFF_SELECTED__", "selected" if f_cfg.get("safesearch", "off") == "off" else "")
        .replace("__FINDER_CFG_SAFESEARCH_MOD_SELECTED__", "selected" if f_cfg.get("safesearch") == "moderate" else "")
        .replace("__FINDER_CFG_SAFESEARCH_STRICT_SELECTED__", "selected" if f_cfg.get("safesearch") == "strict" else "")
        .replace("__FINDER_CFG_MAX_RESULTS__", str(f_cfg.get("max_results", 25)))
        .replace("__FINDER_CFG_MAX_SCRAPE__", str(f_cfg.get("max_pages_to_scrape", 18)))
        .replace("__FINDER_CFG_MIN_SIM__", str(f_cfg.get("min_similarity", 10)))
        .replace("__FINDER_CFG_TIMEOUT__", str(f_cfg.get("timeout", 8)))
        .replace("__FINDER_CFG_VERIFY_LINKS__", "checked" if f_cfg.get("verify_links", True) else "")
        .replace("__CHECKED_SCANNER_TAB__", "checked" if s.get("enable_scanner_tab", True) else "")
        .replace("__SCANNER_TAB_DISPLAY__", "" if s.get("enable_scanner_tab", True) else "display:none;")
        .replace("__AUTO_SCAN_INTERVAL__", str(cur_auto_scan_interval))
        .replace("__DISK_FREE_THRESHOLD_GB__", cur_disk_thresh_str)
        .replace("__ARR_SERVICES_STR__", html.escape(arr_services_str))
        .replace("__CHECKED_AUTO_RESEARCH_DEAD__", "checked" if s.get("auto_research_dead_links", False) else "")
        .replace("__CHECKED_DL_DONE__", "checked" if s.get("delete_on_dl_complete") else "")
        .replace("__CHECKED_AUTO__", "checked" if s.get("auto_clean_import") else "")
        .replace("__CHECKED_DEL__", "checked" if s.get("delete_on_provider") else "")
        .replace("__TELEGRAM_BOT_TOKEN__", html.escape(str(s.get("telegram_bot_token", ""))))
        .replace("__TELEGRAM_CHAT_ID__", html.escape(str(s.get("telegram_chat_id", ""))))
        .replace("__OMNISYM_PUBLIC_URL__", html.escape(str(s.get("omnisym_public_url", ""))))
        .replace("__CHECKED_TG_ENABLED__", "checked" if s.get("telegram_enabled", False) else "")
        .replace("__CHECKED_TG_SCAN_START__", "checked" if s.get("telegram_notify_scan_start", True) else "")
        .replace("__CHECKED_TG_SCAN_COMPLETE__", "checked" if s.get("telegram_notify_scan_complete", True) else "")
        .replace("__CHECKED_TG_DEAD_LINK__", "checked" if s.get("telegram_notify_dead_link", True) else "")
        .replace("__CHECKED_TG_DL_COMPLETE__", "checked" if s.get("telegram_notify_download_complete", True) else "")
        .replace("__CHECKED_TG_PROGRESS__", "checked" if s.get("telegram_notify_progress", True) else "")
        .replace("__CHECKED_TG_CLEAN_DEAD__", "checked" if s.get("telegram_notify_clean_dead", True) else "")
        .replace("__CHECKED_TG_ERROR__", "checked" if s.get("telegram_notify_error", True) else "")
        .replace("__CHECKED_TG_DISK_SPACE__", "checked" if s.get("telegram_notify_disk_space", True) else "")
    )
    return HTMLResponse(page)


@router.post("/api/stats/reset")
async def reset_global_download_stats():
    async with state_lock:
        settings_db["global_download_stat"] = {
            "count": 0,
            "total_bytes": 0,
            "total_duration": 0.0,
            "avg_speed": 0,
        }
        save_state()
    return {"ok": True}

import os as _os
from pathlib import Path as _Path
from fastapi import Body as _Body, Query as _Query
from fastapi.responses import JSONResponse as _JSONResponse


@router.get("/api/fs/browse")
async def api_fs_browse(path: str = _Query("")):
    dl_base = str(settings_db.get("download_base_dir") or "/mnt/virtual/Medias/DL")
    sym_base = str(settings_db.get("symlinks_base_dir") or "/mnt/virtual/Medias")
    raw = (path or "").strip()
    target = _Path(raw) if raw else _Path(dl_base)
    if not target.exists() or not target.is_dir():
        for cand in (target.parent, _Path(dl_base), _Path(sym_base), _Path("/mnt"), _Path("/")):
            if cand.exists() and cand.is_dir():
                target = cand
                break
    target = target.resolve()
    dirs = []
    try:
        for entry in sorted(_os.scandir(target), key=lambda e: e.name.lower()):
            if entry.is_dir():
                dirs.append({"name": entry.name, "path": str(_Path(entry.path))})
    except PermissionError:
        pass
    parent = str(target.parent) if target != target.parent else None
    roots = []
    for label, p in [("DL", dl_base), ("Symlinks", sym_base), ("Medias", "/mnt/virtual/Medias"), ("/mnt", "/mnt")]:
        if p and _Path(p).exists() and all(r["path"] != str(_Path(p).resolve()) for r in roots):
            roots.append({"label": label, "path": str(_Path(p).resolve())})
    return {
        "current": str(target),
        "parent": parent,
        "dirs": dirs,
        "roots": roots,
        "dl_base": str(_Path(dl_base).resolve()) if _Path(dl_base).exists() else dl_base,
        "sym_base": str(_Path(sym_base).resolve()) if _Path(sym_base).exists() else sym_base,
    }


@router.post("/api/fs/mkdir")
async def api_fs_mkdir(payload: dict = _Body(...)):
    parent = _Path(str(payload.get("parent") or "")).resolve()
    name = str(payload.get("name") or "").strip().replace("/", "_")
    if not name or name in (".", "..") or not parent.is_dir():
        return _JSONResponse({"ok": False, "error": "Dossier invalide"}, status_code=400)
    new_dir = parent / name
    new_dir.mkdir(parents=True, exist_ok=True)
    return {"ok": True, "path": str(new_dir)}


def _normalize_favorite_paths(raw_paths: Any) -> List[str]:
    """Normalise et déduplique la liste des dossiers favoris sans rejeter les noms spéciaux (ex: .-18, _*)."""
    if not isinstance(raw_paths, list):
        return []
    cleaned_list: List[str] = []
    seen = set()
    for item in raw_paths:
        if not isinstance(item, str):
            continue
        raw = item.strip()
        if not raw or "\x00" in raw or len(raw) > 1024 or not raw.startswith("/"):
            continue
        norm = str(_Path(raw).resolve(strict=False))
        if norm not in seen:
            seen.add(norm)
            cleaned_list.append(norm)
        if len(cleaned_list) >= 50:
            break
    return cleaned_list


@router.get("/api/fs/favorites")
async def api_fs_favorites_get():
    favs = _normalize_favorite_paths(settings_db.get("explorer_favorites", []))
    return {"ok": True, "favorites": favs}


@router.post("/api/fs/favorites")
async def api_fs_favorites_save(payload: dict = _Body(...)):
    async with state_lock:
        current = _normalize_favorite_paths(settings_db.get("explorer_favorites", []))
        if "favorites" in payload:
            updated = _normalize_favorite_paths(payload.get("favorites"))
        else:
            action = str(payload.get("action") or "toggle").strip().lower()
            single = _normalize_favorite_paths([payload.get("path")])
            if not single:
                return _JSONResponse({"ok": False, "error": "Chemin favori invalide"}, status_code=400)
            target_path = single[0]
            if action == "add":
                updated = current if target_path in current else (current + [target_path])[:50]
            elif action == "remove":
                updated = [p for p in current if p != target_path]
            else:
                updated = [p for p in current if p != target_path] if target_path in current else (current + [target_path])[:50]
        settings_db["explorer_favorites"] = updated
        save_state()
    return {"ok": True, "favorites": updated}
