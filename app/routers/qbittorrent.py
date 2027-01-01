import asyncio
import hashlib
import secrets
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from fastapi import APIRouter, File, Form, Request, UploadFile, Body
from fastapi.responses import JSONResponse, PlainTextResponse

from app.alldebrid import (
    alldebrid_delete_magnet,
    alldebrid_upload_file,
    alldebrid_upload_magnet,
)
from app.bencode import get_subfolder_name, is_hash_name, parse_magnet_uri, parse_torrent_bytes, parse_torrent_files, sanitize_filename
from app.config import logger
from app.state import (
    categories_db,
    get_services_config,
    resolve_service,
    save_state,
    settings_db,
    state_lock,
    torrents_db,
)
from app.storage import (
    is_already_imported_by_arr,
    refresh_rclone_vfs,
    remove_local_artifacts,
    resolve_effective_save_dir,
)

router = APIRouter()


@router.post("/api/v2/auth/login")
async def qb_login(username: str = Form(""), password: str = Form("")):
    req_user = settings_db.get("username", "").strip()
    req_pass = settings_db.get("password", "").strip()
    if req_user and req_pass:
        if not (secrets.compare_digest(username, req_user) and secrets.compare_digest(password, req_pass)):
            return PlainTextResponse("Fails.", status_code=403)
    token = hashlib.sha256(f"{req_user}:{req_pass}".encode()).hexdigest()[:32]
    resp = PlainTextResponse("Ok.")
    resp.set_cookie("SID", token, httponly=True)
    return resp


@router.get("/api/v2/app/version")
async def qb_version():
    return PlainTextResponse("v4.6.5")


@router.get("/api/v2/app/webapiVersion")
async def qb_webapi_version():
    return PlainTextResponse("2.9.3")


@router.get("/api/v2/app/preferences")
async def qb_preferences():
    return JSONResponse(
        {
            "save_path": str(settings_db["download_base_dir"]),
            "temp_path_enabled": False,
            "create_subfolder_enabled": True,
            "max_ratio_enabled": True,
            "max_ratio": 1.0,
            "max_ratio_act": 0,
        }
    )


@router.get("/api/v2/torrents/categories")
async def qb_categories():
    return JSONResponse(categories_db)


@router.post("/api/v2/torrents/createCategory")
async def qb_create_category(category: str = Form(...), savePath: str = Form("")):
    cat = category.strip()
    async with state_lock:
        svcs = get_services_config()
        if cat not in svcs:
            default_mode = "download" if "whisparr" in cat.lower() else "symlink"
            svcs[cat] = {"mode": default_mode, "subpath": savePath.strip() or cat}
            save_state()
        _, target_dir = resolve_service(cat)
        target_dir.mkdir(parents=True, exist_ok=True)
        categories_db[cat] = {"name": cat, "savePath": str(target_dir)}
    return PlainTextResponse("Ok.")


@router.post("/api/v2/torrents/add")
async def qb_add_torrent(
    request: Request,
    urls: Optional[str] = Form(None),
    category: Optional[str] = Form("tv-sonarr"),
    savepath: Optional[str] = Form(None),
    torrents: Optional[List[UploadFile]] = File(None),
    root_folder: Optional[str] = Form(None),
    subfolder_mode: Optional[str] = Form(None),
    subfolder_custom: Optional[str] = Form(None),
):
    cat = (category or "tv-sonarr").strip()
    mode, configured_dir = resolve_service(cat)
    save_dir = Path(savepath.strip()) if (savepath and savepath.strip()) else configured_dir
    save_dir.mkdir(parents=True, exist_ok=True)

    if subfolder_mode:
        sub_mode = subfolder_mode.strip().lower()
    elif root_folder is not None and str(root_folder).lower() in ("true", "1"):
        sub_mode = "auto"
    elif root_folder is not None and str(root_folder).lower() in ("false", "0"):
        sub_mode = "none"
    else:
        sub_mode = settings_db.get("default_subfolder_mode", "none").strip().lower()

    if sub_mode not in ("none", "auto", "manual"):
        sub_mode = "none"

    clean_custom = sanitize_filename(subfolder_custom.strip()) if subfolder_custom else ""
    if sub_mode == "manual" and not clean_custom:
        clean_custom = sanitize_filename(settings_db.get("default_subfolder_custom", "").strip())

    async with httpx.AsyncClient() as client:
        if urls:
            for raw_url in [u.strip() for u in urls.splitlines() if u.strip()]:
                info_hash, name = parse_magnet_uri(raw_url)
                ad_data = await alldebrid_upload_magnet(client, raw_url)
                ad_id = int(ad_data["id"])
                ad_name_raw = str(ad_data.get("name") or "").strip()
                # Protéger le nom extrait du lien magnet (dn=) s'il existe et que le provider retourne un hash
                if is_hash_name(ad_name_raw, info_hash) and not is_hash_name(name, info_hash):
                    ad_name = name
                else:
                    ad_name = ad_name_raw or name

                is_ready = bool(ad_data.get("ready", False))
                fail_uncached = bool(settings_db.get("fail_uncached", False))
                initial_state = "error" if (fail_uncached and not is_ready) else "downloading"
                initial_err_msg = "Torrent non disponible en cache Debrid (fail_uncached activé)" if (fail_uncached and not is_ready) else ""
                now_ts = int(time.time())

                async with state_lock:
                    effective_save_dir, sub_resolved = resolve_effective_save_dir(
                        save_dir, ad_name, sub_mode, clean_custom, exclude_hash=info_hash
                    )
                    torrents_db[info_hash] = {
                        "hash": info_hash,
                        "ad_id": ad_id,
                        "name": ad_name,
                        "magnet_uri": raw_url,
                        "category": cat,
                        "transfer_mode": mode,
                        "save_path": str(effective_save_dir),
                        "content_path": str(effective_save_dir / sanitize_filename(ad_name)),
                        "linked_paths": [],
                        "size": int(ad_data.get("size") or 0),
                        "progress": 0.0,
                        "state": initial_state,
                        "added_on": now_ts,
                        "last_progress_ts": float(now_ts),
                        "last_downloaded_bytes": 0,
                        "completion_on": -1,
                        "deleted_on_ad": False,
                        "error_msg": initial_err_msg,
                        "is_debrided": is_ready,
                        "debrid_cached": is_ready,
                        "seeders": 0,
                        "cloud_status": "Débridé (Cache)" if is_ready else "En attente débridage",
                        "subfolder_mode": sub_mode,
                        "custom_subfolder": clean_custom,
                        "subfolder_resolved": sub_resolved,
                        "from_arr": True,
                    }
                    save_state()
                logger.info(f"Magnet ajouté [{cat} | {mode} -> {effective_save_dir}] ID={ad_id} ({info_hash[:8]}) : {ad_name}")

        if torrents:
            for up_file in torrents:
                raw_bytes = await up_file.read()
                info_hash, name = parse_torrent_bytes(raw_bytes)
                ad_data = await alldebrid_upload_file(client, up_file.filename or f"{info_hash}.torrent", raw_bytes)
                ad_id = int(ad_data["id"])
                ad_name_raw = str(ad_data.get("name") or "").strip()
                real_hash = str(ad_data.get("hash") or "").strip().lower()
                if real_hash:
                    info_hash = real_hash
                if is_hash_name(ad_name_raw, info_hash) and not is_hash_name(name, info_hash):
                    ad_name = name
                else:
                    ad_name = ad_name_raw or name

                is_ready = bool(ad_data.get("ready", False))
                fail_uncached = bool(settings_db.get("fail_uncached", False))
                initial_state = "error" if (fail_uncached and not is_ready) else "downloading"
                initial_err_msg = "Torrent non disponible en cache Debrid (fail_uncached activé)" if (fail_uncached and not is_ready) else ""
                now_ts = int(time.time())
                parsed_files = parse_torrent_files(raw_bytes)

                async with state_lock:
                    effective_save_dir, sub_resolved = resolve_effective_save_dir(
                        save_dir, ad_name, sub_mode, clean_custom, exclude_hash=info_hash
                    )
                    entry_dict: Dict[str, Any] = {
                        "hash": info_hash,
                        "ad_id": ad_id,
                        "name": ad_name,
                        "magnet_uri": f"magnet:?xt=urn:btih:{info_hash}&dn={ad_name}",
                        "category": cat,
                        "transfer_mode": mode,
                        "save_path": str(effective_save_dir),
                        "content_path": str(effective_save_dir / sanitize_filename(ad_name)),
                        "linked_paths": [],
                        "size": int(ad_data.get("size") or 0),
                        "progress": 0.0,
                        "state": initial_state,
                        "added_on": now_ts,
                        "last_progress_ts": float(now_ts),
                        "last_downloaded_bytes": 0,
                        "completion_on": -1,
                        "deleted_on_ad": False,
                        "error_msg": initial_err_msg,
                        "is_debrided": is_ready,
                        "debrid_cached": is_ready,
                        "seeders": 0,
                        "cloud_status": "Débridé (Cache)" if is_ready else "En attente débridage",
                        "subfolder_mode": sub_mode,
                        "custom_subfolder": clean_custom,
                        "subfolder_resolved": sub_resolved,
                        "from_arr": True,
                    }
                    if len(parsed_files) > 1:
                        entry_dict["folder_files"] = parsed_files
                    torrents_db[info_hash] = entry_dict
                    save_state()
                logger.info(f"Fichier .torrent ajouté [{cat} | {mode} -> {effective_save_dir}] ID={ad_id} ({info_hash[:8]}) : {ad_name}")

    return PlainTextResponse("Ok.")


def _compute_qb_state_info(item: Dict[str, Any], info_hash: str) -> Tuple[str, int, int]:
    """
    Retourne (qb_state, num_seeds, eta) cohérents avec les états qBittorrent réels :
    - 'error' si en échec
    - 'checkingDL' si en cours de copie/vérification locale
    - 'pausedUP' si terminé
    - 'pausedDL' si en pause
    - 'metaDL' si le nom est encore un hash ou en attente de métadonnées
    - 'stalledDL' si aucun seeder et aucune vitesse sur le torrent Debrid
    - 'downloading' si téléchargement actif
    """
    progress = float(item.get("progress") or 0.0)
    raw_state = item.get("state") or "downloading"
    is_debrided = bool(item.get("is_debrided", False)) or progress >= 1.0
    seeders = int(item.get("seeders") or 0)
    speed = int(item.get("dlspeed") or item.get("cloud_speed") or 0)

    if raw_state == "error":
        return "error", 0, 86400
    if raw_state == "copying":
        return "checkingDL", 1, (0 if progress >= 1.0 else 10)
    if raw_state in ("stalledUP", "uploading", "completed", "pausedUP") or progress >= 1.0:
        return "pausedUP", 1, 0
    if raw_state in ("pausedDL", "conflict"):
        return "pausedDL", seeders, 86400

    # Torrents en attente de débridage cloud (non encore prêts)
    if not is_debrided:
        if is_hash_name(item.get("name"), info_hash):
            return "metaDL", 0, 86400
        if seeders == 0 and speed == 0:
            return "stalledDL", 0, 86400

    num_seeds = 1 if is_debrided else max(1, seeders)
    eta = 0 if progress >= 1.0 else (10 if speed > 0 else 86400)
    return raw_state, num_seeds, eta


@router.get("/api/v2/torrents/info")
async def qb_torrents_info(category: Optional[str] = None, hashes: Optional[str] = None):
    hash_filter = {h.strip().lower() for h in hashes.split("|")} if hashes else None
    result = []
    async with state_lock:
        for h, item in torrents_db.items():
            if category and item.get("category") != category:
                continue
            if hash_filter and h.lower() not in hash_filter:
                continue
            size = int(item.get("size") or 0)
            progress = float(item.get("progress") or 0.0)
            downloaded = size if progress >= 1.0 else int(size * progress)
            qb_state, num_seeds, eta = _compute_qb_state_info(item, h)

            result.append(
                {
                    "hash": h,
                    "name": item.get("name") or h,
                    "size": size,
                    "progress": progress,
                    "dlspeed": int(item.get("dlspeed") or item.get("cloud_speed") or 0),
                    "upspeed": 0,
                    "priority": 1,
                    "num_seeds": num_seeds,
                    "num_leechs": 0,
                    "ratio": 1.0,
                    "ratio_limit": 1.0,
                    "max_ratio": 1.0,
                    "seeding_time": 86400,
                    "seeding_time_limit": 0,
                    "max_seeding_time": 0,
                    "time_active": 86400,
                    "has_seed_limit_reached": True,
                    "eta": eta,
                    "state": qb_state,
                    "category": item.get("category") or "",
                    "save_path": item.get("save_path") or str(settings_db["download_base_dir"]),
                    "content_path": item.get("content_path") or str(settings_db["download_base_dir"]),
                    "added_on": item.get("added_on", 0),
                    "completion_on": item.get("completion_on", -1),
                    "amount_left": max(0, size - downloaded),
                    "completed": downloaded,
                    "total_size": size,
                }
            )
    return JSONResponse(result)


@router.get("/api/v2/torrents/files")
async def qb_torrents_files(hash: str):
    item = torrents_db.get(hash.lower())
    if not item:
        return JSONResponse([])
    cpath = Path(item.get("content_path", ""))
    files_list = []
    if cpath.is_file():
        files_list.append({"index": 0, "name": cpath.name, "size": item.get("size", 0), "progress": 1.0, "priority": 1})
    elif cpath.is_dir():
        for idx, f in enumerate(sorted(cpath.iterdir())):
            files_list.append({"index": idx, "name": f"{cpath.name}/{f.name}", "size": 0, "progress": 1.0, "priority": 1})
    return JSONResponse(files_list)


ALLOWED_DELETE_MODES = {
    "magnet": ("local", "local_and_magnets", "omnisym", "omnisym_magnets", "all"),
    "torrent": ("local", "local_and_magnets", "omnisym", "omnisym_magnets", "all"),
    "direct": ("local", "omnisym", "both"),
}

DELETE_MODE_TARGETS = {
    "local": {"local": True, "magnets": False, "omnisym": False},
    "local_and_magnets": {"local": True, "magnets": True, "omnisym": False},
    "omnisym": {"local": False, "magnets": False, "omnisym": True},
    "omnisym_magnets": {"local": False, "magnets": True, "omnisym": True},
    "all": {"local": True, "magnets": True, "omnisym": True},
    "both": {"local": True, "magnets": False, "omnisym": True},
}


def _detect_item_type(item: dict) -> str:
    if bool(item.get("is_ddl")):
        return "direct"
    explicit = str(item.get("item_type") or "").strip().lower()
    if explicit in ("magnet", "torrent", "direct"):
        return explicit
    mag = str(item.get("magnet_uri") or "").strip().lower()
    if mag.startswith("magnet:?"):
        return "magnet"
    return "torrent"



def get_recent_delete_audits(limit: int = 10) -> List[Dict[str, Any]]:
    import json as _json
    audit_path = Path("data/delete_audit.jsonl")
    if not audit_path.exists():
        return []
    try:
        lines = audit_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        out: List[Dict[str, Any]] = []
        for raw in reversed(lines[-max(1, int(limit)):]):
            raw = raw.strip()
            if not raw:
                continue
            try:
                out.append(_json.loads(raw))
            except Exception:
                continue
        return out
    except Exception:
        return []

def _write_delete_audit_log(entry: dict) -> None:
    import json as _json
    from datetime import datetime as _dt, timezone as _tz

    entry["timestamp"] = _dt.now(_tz.utc).isoformat()
    audit_path = Path("data/delete_audit.jsonl")
    try:
        audit_path.parent.mkdir(parents=True, exist_ok=True)
        with audit_path.open("a", encoding="utf-8") as fh:
            fh.write(_json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception as exc:
        logger.warning(f"[AUDIT][DELETE] Ecriture fichier audit impossible : {exc}")

    logger.info(
        f"[AUDIT][DELETE] id={entry.get('audit_id')} status={entry.get('status')} "
        f"mode={entry.get('delete_mode')} count={len(entry.get('hashes', []))} "
        f"steps={entry.get('summary')}"
    )


async def _execute_typed_deletion(
    target_hashes: List[str],
    delete_mode: str,
    requested_item_type: Optional[str] = None,
    confirmed: bool = True,
    source: str = "api",
) -> JSONResponse:
    import uuid as _uuid

    audit_id = _uuid.uuid4().hex[:12]
    clean_mode = (delete_mode or "").strip().lower()
    clean_req_type = (requested_item_type or "").strip().lower() or None

    if not target_hashes:
        return JSONResponse(
            {
                "status": "error",
                "code": "EMPTY_HASHES",
                "message": "Aucun identifiant d'element fourni pour la suppression.",
                "audit_id": audit_id,
            },
            status_code=400,
        )

    if not confirmed:
        return JSONResponse(
            {
                "status": "error",
                "code": "CONFIRMATION_REQUIRED",
                "message": "Confirmation explicite requise avant suppression.",
                "audit_id": audit_id,
            },
            status_code=400,
        )

    if clean_req_type is not None and clean_req_type not in ALLOWED_DELETE_MODES:
        return JSONResponse(
            {
                "status": "error",
                "code": "INVALID_ITEM_TYPE",
                "message": f"Type d'element inconnu : '{clean_req_type}'. Types valides : magnet, torrent, direct.",
                "audit_id": audit_id,
            },
            status_code=400,
        )

    if clean_mode not in DELETE_MODE_TARGETS:
        return JSONResponse(
            {
                "status": "error",
                "code": "UNKNOWN_DELETE_MODE",
                "message": f"Mode de suppression inconnu : '{clean_mode}'.",
                "allowed_modes_by_type": {k: list(v) for k, v in ALLOWED_DELETE_MODES.items()},
                "audit_id": audit_id,
            },
            status_code=400,
        )

    # Phase 1 : Inspection & validation de compatibilite avant toute modification
    resolved_items = []
    missing_hashes = []
    async with state_lock:
        for h in target_hashes:
            item = torrents_db.get(h)
            if not item:
                missing_hashes.append(h)
                continue
            actual_type = _detect_item_type(item)
            if clean_req_type is not None:
                # magnet et torrent partagent la meme famille, mais direct est strictement separe
                req_is_direct = clean_req_type == "direct"
                act_is_direct = actual_type == "direct"
                if req_is_direct != act_is_direct:
                    return JSONResponse(
                        {
                            "status": "error",
                            "code": "ITEM_TYPE_MISMATCH",
                            "message": (
                                f"Type incompatible pour '{item.get('name') or h}' : "
                                f"type reel='{actual_type}', type demande='{clean_req_type}'."
                            ),
                            "hash": h,
                            "actual_type": actual_type,
                            "audit_id": audit_id,
                        },
                        status_code=400,
                    )
            allowed_for_item = ALLOWED_DELETE_MODES[actual_type]
            if clean_mode not in allowed_for_item:
                return JSONResponse(
                    {
                        "status": "error",
                        "code": "INCOMPATIBLE_DELETE_MODE",
                        "message": (
                            f"Le mode '{clean_mode}' est incompatible avec un element de type '{actual_type}' "
                            f"({item.get('name') or h}). Modes autorises : {', '.join(allowed_for_item)}."
                        ),
                        "hash": h,
                        "item_type": actual_type,
                        "delete_mode": clean_mode,
                        "allowed_modes": list(allowed_for_item),
                        "audit_id": audit_id,
                    },
                    status_code=400,
                )
            resolved_items.append(
                {
                    "hash": h,
                    "name": str(item.get("name") or h),
                    "item_type": actual_type,
                    "ad_id": item.get("ad_id"),
                    "deleted_on_ad": bool(item.get("deleted_on_ad")),
                    "snapshot": dict(item),
                }
            )

    if not resolved_items and missing_hashes:
        err_payload = {
            "status": "error",
            "code": "ITEMS_NOT_FOUND",
            "message": f"Aucun element trouve dans OmniSym pour les identifiants fournis ({len(missing_hashes)}).",
            "missing_hashes": missing_hashes,
            "audit_id": audit_id,
        }
        _write_delete_audit_log(
            {
                "audit_id": audit_id,
                "source": source,
                "status": "error",
                "delete_mode": clean_mode,
                "hashes": target_hashes,
                "summary": {"missing": missing_hashes},
            }
        )
        return JSONResponse(err_payload, status_code=404)

    plan = DELETE_MODE_TARGETS[clean_mode]
    targets_requested = [k for k, enabled in plan.items() if enabled]

    steps = {
        "local": {"requested": plan["local"], "succeeded": [], "failed": []},
        "magnets": {"requested": plan["magnets"], "succeeded": [], "failed": []},
        "omnisym": {"requested": plan["omnisym"], "succeeded": [], "failed": []},
    }
    if missing_hashes:
        for mh in missing_hashes:
            steps["omnisym"]["failed"].append({"hash": mh, "name": mh, "error": "Element introuvable dans OmniSym"})

    # Etape 1 : Suppression locale (disque / symlinks)
    if plan["local"]:
        for info in resolved_items:
            h = info["hash"]
            try:
                async with state_lock:
                    live_item = torrents_db.get(h) or info["snapshot"]
                    remove_local_artifacts(live_item)
                    if not plan["omnisym"] and h in torrents_db:
                        torrents_db[h]["linked_paths"] = []
                        torrents_db[h]["content_path"] = ""
                        torrents_db[h]["files_linked"] = 0
                        torrents_db[h]["progress"] = 0.0
                        torrents_db[h]["completion_on"] = -1
                        torrents_db[h]["state"] = "pausedDL"
                        torrents_db[h]["dlspeed"] = 0
                        torrents_db[h]["eta"] = 0
                        torrents_db[h].pop("folder_files", None)
                steps["local"]["succeeded"].append({"hash": h, "name": info["name"]})
            except Exception as exc:
                logger.error(f"[AUDIT][DELETE] Echec suppression locale pour {h[:8]} ({info['name']}) : {exc}")
                steps["local"]["failed"].append({"hash": h, "name": info["name"], "error": str(exc)})

    # Etape 2 : Suppression des magnets associes (debrideur)
    if plan["magnets"]:
        api_key = str(settings_db.get("api_key") or "").strip()
        items_with_magnet = [
            info for info in resolved_items
            if info["ad_id"] and str(info["ad_id"]).isdigit() and not info["deleted_on_ad"]
        ]
        items_without_magnet = [
            info for info in resolved_items
            if not (info["ad_id"] and str(info["ad_id"]).isdigit()) or info["deleted_on_ad"]
        ]
        for info in items_without_magnet:
            steps["magnets"]["succeeded"].append(
                {
                    "hash": info["hash"],
                    "name": info["name"],
                    "note": "Deja supprime ou aucun ID magnet associe",
                }
            )
        if items_with_magnet:
            if not api_key:
                for info in items_with_magnet:
                    steps["magnets"]["failed"].append(
                        {
                            "hash": info["hash"],
                            "name": info["name"],
                            "error": "Cle API debrideur manquante",
                        }
                    )
            else:
                async with httpx.AsyncClient() as client:
                    for info in items_with_magnet:
                        h = info["hash"]
                        try:
                            await alldebrid_delete_magnet(client, int(info["ad_id"]))
                            async with state_lock:
                                if h in torrents_db:
                                    torrents_db[h]["deleted_on_ad"] = True
                            steps["magnets"]["succeeded"].append(
                                {"hash": h, "name": info["name"], "ad_id": int(info["ad_id"])}
                            )
                        except Exception as exc:
                            logger.error(f"[AUDIT][DELETE] Echec suppression magnet {info['ad_id']} ({h[:8]}) : {exc}")
                            steps["magnets"]["failed"].append(
                                {"hash": h, "name": info["name"], "ad_id": int(info["ad_id"]), "error": str(exc)}
                            )

    # Etape 3 : Suppression cote OmniSym (file d'attente / etat)
    if plan["omnisym"]:
        try:
            async with state_lock:
                for info in resolved_items:
                    h = info["hash"]
                    try:
                        torrents_db.pop(h, None)
                        steps["omnisym"]["succeeded"].append({"hash": h, "name": info["name"]})
                    except Exception as exc:
                        steps["omnisym"]["failed"].append({"hash": h, "name": info["name"], "error": str(exc)})
                save_state()
        except Exception as exc:
            logger.error(f"[AUDIT][DELETE] Echec sauvegarde etat OmniSym : {exc}")
            for info in resolved_items:
                if not any(x["hash"] == info["hash"] for x in steps["omnisym"]["failed"]):
                    steps["omnisym"]["failed"].append({"hash": info["hash"], "name": info["name"], "error": str(exc)})
    else:
        try:
            async with state_lock:
                save_state()
        except Exception as exc:
            logger.warning(f"[AUDIT][DELETE] Echec sauvegarde etat apres suppression partielle : {exc}")

    total_ok = sum(len(steps[k]["succeeded"]) for k in ("local", "magnets", "omnisym") if steps[k]["requested"])
    total_err = sum(len(steps[k]["failed"]) for k in ("local", "magnets", "omnisym"))

    if total_err == 0 and total_ok > 0:
        overall_status = "success"
        http_code = 200
    elif total_ok > 0 and total_err > 0:
        overall_status = "partial"
        http_code = 207
    else:
        overall_status = "error"
        http_code = 500

    audit_record = {
        "audit_id": audit_id,
        "source": source,
        "status": overall_status,
        "delete_mode": clean_mode,
        "targets_requested": targets_requested,
        "hashes": target_hashes,
        "items": [{"hash": x["hash"], "name": x["name"], "item_type": x["item_type"]} for x in resolved_items],
        "summary": {
            k: {"ok": len(steps[k]["succeeded"]), "failed": len(steps[k]["failed"])}
            for k in ("local", "magnets", "omnisym")
            if steps[k]["requested"]
        },
        "errors": {
            k: steps[k]["failed"]
            for k in ("local", "magnets", "omnisym")
            if steps[k]["failed"]
        },
    }
    _write_delete_audit_log(audit_record)

    return JSONResponse(
        {
            "status": overall_status,
            "audit_id": audit_id,
            "delete_mode": clean_mode,
            "targets_requested": targets_requested,
            "steps": steps,
            "items": audit_record["items"],
        },
        status_code=http_code,
    )


@router.post("/api/items/delete")
async def api_items_delete(payload: dict = Body(...)):
    raw_hashes = payload.get("hashes") or []
    if isinstance(raw_hashes, str):
        target_hashes = [h.strip().lower() for h in raw_hashes.split("|") if h.strip()]
    else:
        target_hashes = [str(h).strip().lower() for h in raw_hashes if str(h).strip()]
    delete_mode = str(payload.get("delete_mode") or payload.get("deleteMode") or "").strip()
    item_type = payload.get("item_type") or payload.get("itemType")
    confirmed = bool(payload.get("confirmed", False))
    return await _execute_typed_deletion(
        target_hashes=target_hashes,
        delete_mode=delete_mode,
        requested_item_type=str(item_type) if item_type is not None else None,
        confirmed=confirmed,
        source="api_json",
    )


@router.post("/api/v2/torrents/delete")
async def qb_torrents_delete(
    hashes: str = Form(...),
    deleteMode: Optional[str] = Form(None),
    delete_mode: Optional[str] = Form(None),
    itemType: Optional[str] = Form(None),
    item_type: Optional[str] = Form(None),
    confirmed: Optional[str] = Form(None),
    deleteFiles: Optional[str] = Form(None),
    deleteProvider: Optional[str] = Form(None),
    keepInQueue: Optional[str] = Form(None),
):
    target_hashes = [h.strip().lower() for h in hashes.split("|") if h.strip()]
    explicit_mode = (deleteMode or delete_mode or "").strip()

    # Mode explicite type (UI OmniSym ou appel API cible)
    if explicit_mode:
        is_confirmed = True if confirmed is None else (confirmed.strip().lower() in ("1", "true", "yes", "on"))
        return await _execute_typed_deletion(
            target_hashes=target_hashes,
            delete_mode=explicit_mode,
            requested_item_type=(itemType or item_type),
            confirmed=is_confirmed,
            source="web_ui",
        )

    # Compatibilite native qBittorrent / Radarr / Sonarr / Prowlarr
    ad_ids_to_delete: List[int] = []
    keep_in_queue = (keepInQueue or "false").lower() == "true"

    if deleteProvider is not None:
        explicit_del_ad = deleteProvider.lower() == "true"
        should_delete_local = (deleteFiles or "false").lower() == "true"
    else:
        explicit_del_ad = None
        should_delete_local = bool(settings_db.get("auto_clean_import")) or (
            (deleteFiles or "false").lower() == "true"
        )

    global_del_provider = bool(settings_db.get("delete_on_provider"))

    async with state_lock:
        for h in target_hashes:
            if keep_in_queue:
                item = torrents_db.get(h)
                if item:
                    if should_delete_local:
                        remove_local_artifacts(item)
                    item["linked_paths"] = []
                    item["content_path"] = ""
                    item["files_linked"] = 0
                    item["progress"] = 0.0
                    item["completion_on"] = -1
                    item["state"] = "pausedDL"
                    item["dlspeed"] = 0
                    item["eta"] = 0
                    item.pop("folder_files", None)
                continue
            item = torrents_db.pop(h, None)
            if item:
                if explicit_del_ad is not None:
                    should_del_ad = explicit_del_ad
                else:
                    is_completed = (
                        float(item.get("progress", 0.0)) >= 1.0
                        and item.get("state") in ("completed", "uploading", "pausedUP", "stalledUP")
                        and int(item.get("completion_on") or 0) > 0
                    )
                    should_del_ad = (
                        global_del_provider
                        or (not is_completed)
                        or (should_delete_local and not is_already_imported_by_arr(item))
                    )

                ad_id_raw = item.get("ad_id")
                if should_del_ad and ad_id_raw and str(ad_id_raw).isdigit() and not item.get("deleted_on_ad"):
                    ad_ids_to_delete.append(int(ad_id_raw))

                if should_delete_local:
                    remove_local_artifacts(item)
        save_state()

    logger.info(
        f"Suppression qBittorrent compat pour {len(target_hashes)} torrent(s) (local={should_delete_local}, ad_ids={ad_ids_to_delete})."
    )

    if ad_ids_to_delete and settings_db.get("api_key"):
        async with httpx.AsyncClient() as client:
            for ad_id in dict.fromkeys(ad_ids_to_delete):
                await alldebrid_delete_magnet(client, ad_id)

    return PlainTextResponse("Ok.")


@router.post("/api/v2/torrents/pause")
async def qb_torrents_pause(hashes: str = Form(...)):
    target_hashes = [h.strip().lower() for h in hashes.split("|") if h.strip()]
    async with state_lock:
        for h in target_hashes:
            if h in torrents_db and torrents_db[h]["state"] not in ("pausedUP", "stalledUP"):
                torrents_db[h]["state"] = "pausedDL"
                torrents_db[h]["dlspeed"] = 0
                torrents_db[h]["retry_status"] = ""
                torrents_db[h].pop("force_start", None)
        save_state()
    return PlainTextResponse("Ok.")


@router.post("/api/v2/torrents/stop")
async def qb_torrents_stop(hashes: str = Form(...)):
    """Arrête immédiatement les téléchargements sélectionnés sans supprimer les fichiers déjà présents."""
    target_hashes = [h.strip().lower() for h in hashes.split("|") if h.strip()]
    async with state_lock:
        for h in target_hashes:
            if h in torrents_db and torrents_db[h]["state"] not in ("pausedUP", "stalledUP"):
                it = torrents_db[h]
                it["state"] = "pausedDL"
                it["dlspeed"] = 0
                it["eta"] = 0
                it["retry_status"] = ""
                it.pop("force_start", None)
                it["restart_nonce"] = int(it.get("restart_nonce") or 0) + 1
        save_state()
    return PlainTextResponse("Ok.")


@router.post("/api/v2/torrents/resume")
async def qb_torrents_resume(hashes: str = Form(...)):
    target_hashes = [h.strip().lower() for h in hashes.split("|") if h.strip()]
    now_ts = int(time.time())
    async with state_lock:
        for h in target_hashes:
            if h in torrents_db:
                it = torrents_db[h]
                if it.get("is_ddl"):
                    has_resolved = bool(it.get("download_url") or it.get("is_mega") or it.get("is_ad_folder"))
                    it["state"] = "queued" if has_resolved else "resolving"
                else:
                    it["state"] = "downloading"
                it["error_msg"] = ""
                it["ready_since"] = now_ts
                it["last_progress_ts"] = float(now_ts)
                it["metadata_since"] = now_ts
                it["rclone_retry_attempt"] = 0
                it["rclone_next_retry_ts"] = 0.0
                it["retry_status"] = ""
        save_state()
    asyncio.create_task(refresh_rclone_vfs("magnets"))
    return PlainTextResponse("Ok.")


def _recompute_save_path_for_category(item: Dict[str, Any], category: str) -> Path:
    _, svc_dir = resolve_service(category)
    sub_mode = str(item.get("subfolder_mode") or "none").strip().lower()
    clean_custom = sanitize_filename(str(item.get("custom_subfolder") or item.get("subfolder") or "").strip())
    if sub_mode == "manual" and clean_custom:
        eff_dir = svc_dir / clean_custom
    elif sub_mode == "auto" and item.get("name"):
        eff_dir = svc_dir / get_subfolder_name(str(item["name"]))
    else:
        eff_dir = svc_dir
    eff_dir.mkdir(parents=True, exist_ok=True)
    return eff_dir


async def _reset_torrent_for_restart(
    item: Dict[str, Any],
    h: str,
    client: httpx.AsyncClient,
    now_ts: int,
    *,
    target_mode: Optional[str] = None,
    target_category: Optional[str] = None,
    clean_local: bool = False,
    force_reupload: bool = True,
) -> None:
    """Réinitialise un téléchargement existant (avec changement optionnel de type/catégorie)."""
    if clean_local:
        remove_local_artifacts(item)
        item["linked_paths"] = []
        item["content_path"] = ""
        item["files_linked"] = 0
        item["completion_on"] = -1
        item["dlspeed"] = 0
        item["avg_speed"] = 0
        item["eta"] = 0

    clean_cat = (target_category or "").strip()
    if clean_cat and clean_cat != "__keep__":
        item["category"] = clean_cat
        eff_dir = _recompute_save_path_for_category(item, clean_cat)
        item["save_path"] = str(eff_dir)

    if item.get("is_ddl"):
        item["transfer_mode"] = "download"
    elif target_mode in ("download", "symlink"):
        item["transfer_mode"] = target_mode
    elif target_mode == "auto":
        resolved_mode, _ = resolve_service(item.get("category", ""))
        item["transfer_mode"] = resolved_mode

    item["restart_nonce"] = int(item.get("restart_nonce") or 0) + 1
    item["error_msg"] = ""
    item["ready_since"] = now_ts
    item["last_progress_ts"] = float(now_ts)
    item["last_downloaded_bytes"] = 0
    item["metadata_since"] = now_ts
    item["missing_count"] = 0
    item["rclone_retry_attempt"] = 0
    item["rclone_next_retry_ts"] = 0.0
    item["retry_status"] = ""
    item["progress"] = 0.0

    if item.get("is_ddl"):
        item["state"] = "resolving"
        item["download_url"] = ""
        item["is_mega"] = False
        item["is_ad_folder"] = False
        item.pop("mega_info", None)
        item.pop("ad_redirect_links", None)
        item.pop("folder_files", None)
        return

    old_ad_id = item.get("ad_id")
    was_deleted_on_ad = bool(item.get("deleted_on_ad"))
    needs_reupload = force_reupload or was_deleted_on_ad or not (old_ad_id and str(old_ad_id).isdigit()) or item.get("state") == "error"

    if not needs_reupload:
        item["state"] = "downloading"
        logger.info(
            f"Redémarrage transfert [{h[:8]}] (mode={item.get('transfer_mode')}, cat={item.get('category')}, AD ID conservé={old_ad_id})"
        )
        return

    item["deleted_on_ad"] = False
    item["is_debrided"] = False
    item["debrid_cached"] = False
    mag = item.get("magnet_uri") or f"magnet:?xt=urn:btih:{h}&dn={item.get('name') or h}"
    try:
        if old_ad_id and str(old_ad_id).isdigit() and not was_deleted_on_ad:
            try:
                await alldebrid_delete_magnet(client, int(old_ad_id))
            except Exception:
                pass
        ad_data = await alldebrid_upload_magnet(client, mag)
        if ad_data and ad_data.get("id"):
            item["ad_id"] = int(ad_data["id"])
            if ad_data.get("name") and not item.get("name"):
                item["name"] = ad_data["name"]
            is_rdy = bool(ad_data.get("ready", False))
            item["is_debrided"] = is_rdy
            item["debrid_cached"] = is_rdy
            item["cloud_status"] = "Débridé (Cache)" if is_rdy else "En attente débridage"
            item["state"] = "downloading"
            logger.info(f"Relance débridage AllDebrid [{h[:8]}] -> nouvel ID={item['ad_id']} (ready={is_rdy})")
        else:
            item["state"] = "downloading"
    except Exception as e:
        logger.warning(f"Échec ré-upload magnet pour {h[:8]} lors du retry: {e}")
        item["state"] = "error"
        item["error_msg"] = f"Échec relance Debrid : {e}"


@router.post("/api/v2/torrents/retry")
async def qb_torrents_retry(hashes: str = Form(...), clean_local: str = Form("false")):
    target_hashes = [h.strip().lower() for h in hashes.split("|") if h.strip()]
    should_clean = clean_local.strip().lower() in ("true", "1", "yes", "on")
    now_ts = int(time.time())
    asyncio.create_task(refresh_rclone_vfs("magnets"))
    async with httpx.AsyncClient() as client:
        async with state_lock:
            for h in target_hashes:
                if h in torrents_db:
                    await _reset_torrent_for_restart(
                        torrents_db[h],
                        h,
                        client,
                        now_ts,
                        clean_local=should_clean,
                        force_reupload=True,
                    )
            save_state()
    return PlainTextResponse("Ok.")


@router.post("/api/v2/torrents/change-mode")
async def qb_torrents_change_mode(
    hashes: str = Form(...),
    transfer_mode: str = Form(""),
    category: str = Form(""),
    reset: str = Form("true"),
):
    target_hashes = [h.strip().lower() for h in hashes.split("|") if h.strip()]
    req_mode = transfer_mode.strip().lower()
    if req_mode not in ("", "auto", "download", "symlink"):
        return JSONResponse({"status": "error", "detail": "Mode de transfert invalide"}, status_code=400)
    req_cat = category.strip()
    should_reset = reset.strip().lower() in ("true", "1", "yes", "on")
    now_ts = int(time.time())
    if should_reset:
        asyncio.create_task(refresh_rclone_vfs("magnets"))

    updated: List[Dict[str, Any]] = []
    async with httpx.AsyncClient() as client:
        async with state_lock:
            for h in target_hashes:
                if h not in torrents_db:
                    continue
                item = torrents_db[h]
                if should_reset:
                    await _reset_torrent_for_restart(
                        item,
                        h,
                        client,
                        now_ts,
                        target_mode=req_mode or None,
                        target_category=req_cat or None,
                        clean_local=True,
                        force_reupload=False,
                    )
                else:
                    if req_cat and req_cat != "__keep__":
                        item["category"] = req_cat
                        item["save_path"] = str(_recompute_save_path_for_category(item, req_cat))
                    if item.get("is_ddl"):
                        item["transfer_mode"] = "download"
                    elif req_mode in ("download", "symlink"):
                        item["transfer_mode"] = req_mode
                    elif req_mode == "auto":
                        resolved_mode, _ = resolve_service(item.get("category", ""))
                        item["transfer_mode"] = resolved_mode
                updated.append({
                    "hash": h,
                    "transfer_mode": item.get("transfer_mode", "symlink"),
                    "category": item.get("category", ""),
                    "save_path": item.get("save_path", ""),
                    "state": item.get("state", "downloading"),
                    "is_ddl": bool(item.get("is_ddl")),
                })
            save_state()

    return JSONResponse({"status": "ok", "updated": updated})


@router.post("/api/v2/torrents/setCategory")
async def qb_torrents_set_category(hashes: str = Form(...), category: str = Form("")):
    target_hashes = [h.strip().lower() for h in hashes.split("|") if h.strip()]
    cat = category.strip()
    async with state_lock:
        for h in target_hashes:
            if h in torrents_db:
                torrents_db[h]["category"] = cat
        save_state()
    return PlainTextResponse("Ok.")


@router.post("/api/v2/torrents/recheck")
async def qb_torrents_recheck(hashes: str = Form(...)):
    return PlainTextResponse("Ok.")


@router.get("/api/v2/torrents/tags")
@router.post("/api/v2/torrents/tags")
async def qb_torrents_tags():
    return JSONResponse([])


@router.get("/api/v2/app/buildInfo")
async def qb_build_info():
    return JSONResponse(
        {
            "qt": "6.6.0",
            "libtorrent": "2.0.10",
            "boost": "1.83.0",
            "openssl": "3.1.4",
            "bitness": 64,
        }
    )


# --- Nzb360 / WebUI Synchronization & Transfer Endpoints ---

@router.get("/api/v2/sync/maindata")
@router.post("/api/v2/sync/maindata")
async def qb_sync_maindata(rid: Optional[int] = 0):
    async with state_lock:
        torrents_dict = {}
        total_dl = 0
        for h, item in torrents_db.items():
            size = int(item.get("size") or 0)
            progress = float(item.get("progress") or 0.0)
            downloaded = size if progress >= 1.0 else int(size * progress)
            total_dl += downloaded
            qb_state, num_seeds, eta = _compute_qb_state_info(item, h)

            torrents_dict[h] = {
                "name": item.get("name") or h,
                "size": size,
                "progress": progress,
                "dlspeed": int(item.get("dlspeed") or item.get("cloud_speed") or 0),
                "upspeed": 0,
                "priority": 1,
                "num_seeds": num_seeds,
                "num_leechs": 0,
                "ratio": 1.0,
                "ratio_limit": 1.0,
                "max_ratio": 1.0,
                "seeding_time": 86400,
                "seeding_time_limit": 0,
                "max_seeding_time": 0,
                "time_active": 86400,
                "has_seed_limit_reached": True,
                "eta": eta,
                "state": qb_state,
                "category": item.get("category") or "",
                "save_path": item.get("save_path") or str(settings_db["download_base_dir"]),
                "content_path": item.get("content_path") or str(settings_db["download_base_dir"]),
                "added_on": item.get("added_on", 0),
                "completion_on": item.get("completion_on", -1),
                "amount_left": max(0, size - downloaded),
                "completed": downloaded,
                "total_size": size,
            }

        cats = {
            cat_name: {"name": cat_name, "savePath": cat_data.get("savePath", "")}
            for cat_name, cat_data in categories_db.items()
        }

    return JSONResponse(
        {
            "rid": (rid or 0) + 1,
            "full_update": True,
            "torrents": torrents_dict,
            "torrents_removed": [],
            "categories": cats,
            "categories_removed": [],
            "tags": [],
            "tags_removed": [],
            "server_state": {
                "connection_status": "connected",
                "dht_nodes": 0,
                "dl_info_data": total_dl,
                "dl_info_speed": 0,
                "dl_rate_limit": 0,
                "up_info_data": total_dl,
                "up_info_speed": 0,
                "up_rate_limit": 0,
                "free_space_on_disk": 1000 * 1024 * 1024 * 1024,
                "total_buffers_size": 0,
                "total_wasted_session": 0,
                "global_ratio": "1.0",
                "use_alt_speed_limits": False,
                "refresh_interval": 2000,
            },
        }
    )


@router.get("/api/v2/transfer/info")
@router.post("/api/v2/transfer/info")
async def qb_transfer_info():
    limit_mb = float(settings_db.get("download_speed_limit", 0))
    limit_bytes = int(limit_mb * 1024 * 1024)
    # Calcul de la vitesse instantanée globale
    async with state_lock:
        current_dlspeed = sum(int(t.get("dlspeed", 0)) for t in torrents_db.values())
    return JSONResponse(
        {
            "connection_status": "connected",
            "dht_nodes": 0,
            "dl_info_data": 0,
            "dl_info_speed": current_dlspeed,
            "dl_rate_limit": limit_bytes,
            "up_info_data": 0,
            "up_info_speed": 0,
            "up_rate_limit": 0,
        }
    )


@router.get("/api/v2/transfer/downloadLimit")
@router.post("/api/v2/transfer/downloadLimit")
async def qb_transfer_download_limit():
    limit_mb = float(settings_db.get("download_speed_limit", 0))
    limit_bytes = int(limit_mb * 1024 * 1024)
    return PlainTextResponse(str(limit_bytes))


@router.get("/api/v2/transfer/uploadLimit")
@router.post("/api/v2/transfer/uploadLimit")
async def qb_transfer_upload_limit():
    return PlainTextResponse("0")


@router.get("/api/v2/transfer/speedLimitsMode")
@router.post("/api/v2/transfer/speedLimitsMode")
async def qb_transfer_speed_limits_mode():
    return PlainTextResponse("0")


@router.post("/api/v2/transfer/setDownloadLimit")
async def qb_transfer_set_download_limit(limit: int = Form(0)):
    limit_mb = round(limit / (1024 * 1024), 2) if limit > 0 else 0.0
    async with state_lock:
        settings_db["download_speed_limit"] = limit_mb
        save_state()
    return PlainTextResponse("Ok.")


@router.post("/api/v2/transfer/setUploadLimit")
async def qb_transfer_set_upload_limit():
    return PlainTextResponse("Ok.")


@router.post("/api/v2/transfer/toggleSpeedLimitsMode")
@router.post("/api/v2/transfer/setSpeedLimitsMode")
async def qb_transfer_toggle_speed_limits_mode():
    return PlainTextResponse("Ok.")


@router.post("/api/v2/transfer/banPeers")
async def qb_transfer_ban_peers():
    return PlainTextResponse("Ok.")


@router.get("/api/v2/torrents/properties")
@router.post("/api/v2/torrents/properties")
async def qb_torrents_properties(hash: str):
    async with state_lock:
        item = torrents_db.get(hash.lower())
    if not item:
        return JSONResponse({}, status_code=404)
    size = int(item.get("size") or 0)
    progress = float(item.get("progress") or 0.0)
    downloaded = size if progress >= 1.0 else int(size * progress)
    return JSONResponse(
        {
            "save_path": item.get("save_path") or str(settings_db["download_base_dir"]),
            "creation_date": item.get("added_on", 0),
            "piece_size": 1024 * 1024,
            "pieces_num": max(1, size // (1024 * 1024)),
            "pieces_have": int(max(1, size // (1024 * 1024)) * progress),
            "comment": f"OmniSym Error: {item.get('error_msg')}" if item.get("state") == "error" else f"OmniSym Transfer ({item.get('transfer_mode', 'symlink')})",
            "total_wasted": 0,
            "total_uploaded": downloaded,
            "total_downloaded": downloaded,
            "up_limit": -1,
            "dl_limit": -1,
            "time_elapsed": 86400,
            "seeding_time": 86400,
            "nb_connections": 1,
            "nb_connections_limit": 100,
            "peers": 0,
            "peers_total": 0,
            "seeds": 0 if item.get("state") == "error" else 1,
            "seeds_total": 0 if item.get("state") == "error" else 1,
            "dl_speed": 0,
            "up_speed": 0,
            "eta": 86400 if item.get("state") == "error" else 0,
            "addition_date": item.get("added_on", 0),
            "completion_on": item.get("completion_on", -1),
        }
    )


@router.get("/api/v2/torrents/trackers")
@router.post("/api/v2/torrents/trackers")
async def qb_torrents_trackers(hash: str):
    item = torrents_db.get(hash.lower(), {})
    is_err = item.get("state") == "error"
    err_msg = item.get("error_msg") or "Erreur Fournisseur Debrid"
    return JSONResponse(
        [
            {
                "url": "**OmniSym Debrid**",
                "status": 4 if is_err else 2,
                "tier": 0,
                "num_peers": 0,
                "num_seeds": 0 if is_err else 1,
                "num_leeches": 0,
                "num_downloaded": 0 if is_err else 1,
                "msg": err_msg if is_err else "OK",
            }
        ]
    )


@router.get("/api/v2/torrents/pieceStates")
@router.post("/api/v2/torrents/pieceStates")
async def qb_torrents_piece_states(hash: str):
    return JSONResponse([2] * 20)
