from typing import Any, Dict, List, Optional
import hashlib
import time
from fastapi import APIRouter, Body
from fastapi.responses import JSONResponse

from app.scanner import scanner_service
from app.bencode import sanitize_filename
from app.state import torrents_db, state_lock, save_state, resolve_service
from app.config import logger

router = APIRouter(prefix="/api/scanner", tags=["scanner"])


@router.get("/status")
async def get_scanner_status():
    return JSONResponse(
        {
            "status": scanner_service.status,
            "progress": scanner_service.progress,
            "last_update": scanner_service.last_update,
            "stats": scanner_service.stats,
            "error_msg": scanner_service.error_msg,
        }
    )


@router.api_route("/start", methods=["GET", "POST"])
@router.api_route("/webhook", methods=["GET", "POST"])
async def start_scanner(force: bool = False, force_full: bool = False):
    result = await scanner_service.start_scan(force=force, force_full=force_full)
    return JSONResponse(result)


@router.api_route("/stop", methods=["GET", "POST"])
@router.api_route("/cancel", methods=["GET", "POST"])
async def stop_scanner():
    result = await scanner_service.stop_scan()
    return JSONResponse(result)


@router.post("/quick_check")
async def quick_check_dead_links():
    result = await scanner_service.check_dead_links_fast()
    return JSONResponse(result)


@router.get("/data")
async def get_scanner_data():
    return JSONResponse(
        {
            "status": scanner_service.status,
            "last_update": scanner_service.last_update,
            "stats": scanner_service.stats,
            "dead_symlinks": scanner_service.dead_symlinks,
            "grouped_magnets": scanner_service.grouped_magnets,
            "total_magnets": scanner_service.total_magnets,
        }
    )


@router.post("/clean_dead_symlinks")
async def clean_dead_symlinks(payload: Dict[str, Any] = Body(default={})):
    paths = payload.get("paths")
    delete_from_arr = bool(payload.get("delete_from_arr", False))
    result = await scanner_service.clean_dead_symlinks(paths, delete_from_arr=delete_from_arr)
    return JSONResponse({"status": "success", **result})


@router.post("/delete_magnets")
async def delete_magnets(payload: Dict[str, Any] = Body(...)):
    items = payload.get("items", [])
    delete_local = bool(payload.get("delete_local", True))
    deleted = await scanner_service.delete_magnets(items, delete_local=delete_local)
    return JSONResponse({"status": "success", "deleted": deleted})


@router.post("/research")
async def trigger_research(payload: Dict[str, Any] = Body(...)):
    media_type = payload.get("media_type", "")
    media_id = payload.get("media_id")
    dead_path = payload.get("dead_path")
    media_instance = payload.get("media_instance")

    if not media_type or media_id is None:
        return JSONResponse({"status": "error", "message": "media_type et media_id requis"}, status_code=400)

    result = await scanner_service.trigger_research_arr(media_type, int(media_id), dead_path, media_instance)
    # Si la recherche a été déclenchée avec succès et qu'un dead_path était fourni, le purger
    if result.get("status") == "success" and dead_path:
        await scanner_service.clean_dead_symlinks([dead_path])
    return JSONResponse(result)


@router.post("/research_all_dead")
async def research_all_dead(payload: Dict[str, Any] = Body(default={})):
    target_paths = payload.get("paths")
    if target_paths is not None:
        path_set = set(target_paths)
        candidates = [d for d in scanner_service.dead_symlinks if d.get("path") in path_set]
    else:
        candidates = scanner_service.dead_symlinks

    matched_dead = [d for d in candidates if d.get("media_id")]
    if not matched_dead:
        return JSONResponse({"status": "warning", "message": "Aucun lien mort associé à une instance *arr"})

    success_count = 0
    cleaned_paths = []
    for item in matched_dead:
        res = await scanner_service.trigger_research_arr(
            item.get("media_type", ""),
            int(item["media_id"]),
            item.get("path"),
            item.get("media_instance"),
        )
        if res.get("status") == "success":
            success_count += 1
            if item.get("path"):
                cleaned_paths.append(item["path"])

    # Nettoyage des liens morts relancés avec succès
    if cleaned_paths:
        await scanner_service.clean_dead_symlinks(cleaned_paths)

    return JSONResponse({
        "status": "success",
        "message": f"Recherche relancée pour {success_count} média(s) dans vos applications *arr.",
        "count": success_count,
    })


@router.post("/download_magnet")
async def download_scanner_magnet(payload: Dict[str, Any] = Body(...)):
    mag_id = payload.get("id")
    name = payload.get("name") or f"Magnet_{mag_id}"
    mag_hash = str(payload.get("hash") or "").strip().lower()
    size = int(payload.get("size") or 0)

    info_hash = mag_hash if mag_hash else hashlib.sha1(f"ad_{mag_id}".encode()).hexdigest()

    _, configured_dir = resolve_service("torrent-direct")
    save_dir = configured_dir
    save_dir.mkdir(parents=True, exist_ok=True)

    async with state_lock:
        torrents_db[info_hash] = {
            "hash": info_hash,
            "ad_id": mag_id,
            "name": name,
            "category": "torrent-direct",
            "transfer_mode": "download",
            "save_path": str(save_dir),
            "content_path": str(save_dir / sanitize_filename(name)),
            "linked_paths": [],
            "size": size,
            "progress": 0.0,
            "state": "downloading",
            "added_on": int(time.time()),
            "completion_on": -1,
            "deleted_on_ad": False,
            "missing_count": 0,
            "is_ddl": False,
        }
        save_state()

    logger.info(f"Magnet depuis Médiathèque envoyé en téléchargement : ID={mag_id} ({name})")
    return JSONResponse({
        "status": "success",
        "message": f"'{name}' a été basculé en téléchargement réel (DL) dans la file !",
        "hash": info_hash,
    })
