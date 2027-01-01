import hashlib
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Body, Form, HTTPException, Request
from fastapi.responses import JSONResponse

from app.alldebrid import alldebrid_upload_file, alldebrid_upload_magnet
from app.bencode import get_subfolder_name, parse_magnet_uri, parse_torrent_bytes, parse_torrent_files, sanitize_filename
from app.storage import resolve_effective_save_dir
from app.config import logger
from app.finder import (
    AVAILABLE_ENGINES,
    load_finder_config,
    parse_torrent_sources,
    restore_finder_config_backup,
    run_finder_search_async,
    save_finder_config,
)
from app.state import resolve_service, save_state, settings_db, state_lock, torrents_db

from app.state import get_ddl_download_dir

router = APIRouter(prefix="/api/finder", tags=["finder"])


@router.get("/config")
async def get_finder_config():
    cfg = load_finder_config()
    out_cfg = dict(cfg)
    out_cfg["has_torrent_sources"] = bool(parse_torrent_sources(str(cfg.get("torrent_sources") or "")))
    return JSONResponse(
        {
            "config": out_cfg,
            "available_engines": AVAILABLE_ENGINES,
        }
    )


@router.post("/config")
async def set_finder_config(payload: Dict[str, Any] = Body(...)):
    cfg = load_finder_config()
    for k, v in payload.items():
        if k not in cfg:
            continue
        if k in ("site_filter", "torrent_sources") and v is None:
            continue
        cfg[k] = v
    save_finder_config(cfg)
    logger.info("Configuration du Finder enregistrée.")
    return JSONResponse({"status": "ok", "config": cfg})


@router.post("/restore")
async def restore_finder_config():
    restored = restore_finder_config_backup()
    if restored is None:
        raise HTTPException(status_code=404, detail="Aucune sauvegarde finder_config.json.bak valide trouvée.")
    out_cfg = dict(restored)
    out_cfg["has_torrent_sources"] = bool(parse_torrent_sources(str(restored.get("torrent_sources") or "")))
    logger.info("Configuration du Finder restaurée depuis finder_config.json.bak.")
    return JSONResponse({"status": "ok", "config": out_cfg})


@router.post("/search")
async def api_finder_search(payload: Dict[str, Any] = Body(...)):
    query = (payload.get("query") or "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="La requête de recherche est vide.")

    cfg = load_finder_config()

    search_mode = str(payload.get("search_mode") or cfg.get("search_mode", "torrent")).strip()
    raw_site_filter = payload["site_filter"] if "site_filter" in payload else cfg.get("site_filter", "rapidgator.net")
    site_filter = str(raw_site_filter or "").strip()
    raw_rss_feeds = payload["rss_feeds"] if "rss_feeds" in payload else cfg.get("rss_feeds", "")
    rss_feeds = str(raw_rss_feeds or "").strip()
    engines = payload.get("engines") or cfg.get("engines")
    region = str(payload.get("region") or cfg.get("region", "fr-fr")).strip()
    safesearch = str(payload.get("safesearch") or cfg.get("safesearch", "off")).strip()

    try:
        max_results = int(payload.get("max_results") or cfg.get("max_results", 25))
    except Exception:
        max_results = 25

    try:
        max_pages_to_scrape = int(payload.get("max_pages_to_scrape") or cfg.get("max_pages_to_scrape", 18))
    except Exception:
        max_pages_to_scrape = 18

    try:
        min_similarity = int(payload.get("min_similarity") or cfg.get("min_similarity", 10))
    except Exception:
        min_similarity = 10

    verify_links = bool(payload.get("verify_links", cfg.get("verify_links", True)))
    use_private_sources = bool(payload.get("use_private_sources", True))

    try:
        timeout = int(payload.get("timeout") or cfg.get("timeout", 8))
    except Exception:
        timeout = 8

    user_agent = cfg.get("user_agent")
    max_workers = int(cfg.get("max_workers", 8))

    logger.info(f"Finder: recherche multi-moteurs lancée pour '{query}' (mode={search_mode}, moteurs={len(engines) if engines else 0})...")

    try:
        results = await run_finder_search_async(
            query=query,
            search_mode=search_mode,
            site_filter=site_filter,
            rss_feeds=rss_feeds,
            use_private_sources=use_private_sources,
            engines=engines,
            region=region,
            safesearch=safesearch,
            max_results=max_results,
            max_pages_to_scrape=max_pages_to_scrape,
            min_similarity=min_similarity,
            verify_links=verify_links,
            timeout=timeout,
            user_agent=user_agent,
            max_workers=max_workers,
        )
        return JSONResponse(results)
    except Exception as exc:
        logger.error(f"Erreur recherche Finder: {exc}", exc_info=True)
        return JSONResponse(
            {
                "pages_scanned": 0,
                "engine_counts": {},
                "engine_errors": {"Erreur": str(exc)},
                "results": [],
                "rejected": [],
                "error": str(exc),
            },
            status_code=500,
        )


@router.post("/download")
async def api_finder_download(payload: Dict[str, Any] = Body(...)):
    """
    Télécharge un ou plusieurs liens trouvés directement dans OmniSym.
    Prend en charge les liens magnet, les fichiers .torrent (téléchargés puis envoyés),
    et les liens DDL (Rapidgator, etc.) envoyés dans la file DDL.
    """
    items = payload.get("items") or []
    single_url = payload.get("url")
    if single_url and not items:
        items = [{"url": single_url, "kind": payload.get("kind", "magnet"), "name": payload.get("name")}]

    if not items:
        raise HTTPException(status_code=400, detail="Aucun élément à télécharger spécifié.")

    cat = (payload.get("category") or "torrent-direct").strip()
    cfg_mode, configured_dir = resolve_service(cat)
    transfer_mode = payload.get("transfer_mode") or cfg_mode
    if transfer_mode not in ("download", "symlink"):
        transfer_mode = cfg_mode
    save_dir = configured_dir
    save_dir.mkdir(parents=True, exist_ok=True)

    sub_mode = (payload.get("subfolder_mode") or settings_db.get("default_subfolder_mode", "none")).strip().lower()
    if sub_mode not in ("none", "auto", "manual"):
        sub_mode = "none"
    clean_custom = sanitize_filename(str(payload.get("subfolder_custom") or payload.get("custom_subfolder") or "").strip())
    if sub_mode == "manual" and not clean_custom:
        clean_custom = sanitize_filename(settings_db.get("default_subfolder_custom", "").strip())

    added_items: List[Dict[str, Any]] = []
    errors: List[str] = []

    async with httpx.AsyncClient(timeout=30.0) as client:
        for entry in items:
            raw_url = str(entry.get("url") or "").strip()
            if not raw_url:
                continue
            item_kind = str(entry.get("kind") or "").lower()
            hint_name = str(entry.get("name") or "").strip()

            try:
                # 1. Liens Magnet
                if raw_url.lower().startswith("magnet:?") or item_kind == "magnet":
                    info_hash, parsed_name = parse_magnet_uri(raw_url)
                    ad_data = await alldebrid_upload_magnet(client, raw_url)
                    ad_id = ad_data.get("id")
                    if str(ad_id).isdigit():
                        ad_id = int(ad_id)
                    ad_name = ad_data.get("name") or parsed_name or hint_name or "Magnet"
                    real_hash = str(ad_data.get("hash") or "").strip().lower()
                    if real_hash:
                        info_hash = real_hash

                    async with state_lock:
                        effective_save_dir, sub_resolved = resolve_effective_save_dir(
                            save_dir, ad_name, sub_mode, clean_custom, exclude_hash=info_hash
                        )
                        torrents_db[info_hash] = {
                            "hash": info_hash,
                            "ad_id": ad_id,
                            "name": ad_name,
                            "magnet_uri": f"magnet:?xt=urn:btih:{info_hash}&dn={ad_name}",
                            "category": cat,
                            "transfer_mode": transfer_mode,
                            "save_path": str(effective_save_dir),
                            "content_path": str(effective_save_dir / sanitize_filename(ad_name)),
                            "linked_paths": [],
                            "size": int(ad_data.get("size") or 0),
                            "progress": 0.0,
                            "state": "downloading",
                            "added_on": int(time.time()),
                            "completion_on": -1,
                            "deleted_on_ad": False,
                            "missing_count": 0,
                            "is_ddl": False,
                            "subfolder_mode": sub_mode,
                            "custom_subfolder": clean_custom,
                            "subfolder_resolved": sub_resolved,
                        }
                        save_state()
                    added_items.append({"hash": info_hash, "name": ad_name, "type": "magnet"})

                # 2. Liens de fichiers .torrent distants
                elif ".torrent" in raw_url.lower() or item_kind == "torrent":
                    # Télécharger le fichier .torrent
                    resp = await client.get(raw_url, headers={"User-Agent": "OmniSym"}, follow_redirects=True)
                    resp.raise_for_status()
                    torrent_bytes = resp.content

                    info_hash, torrent_name = parse_torrent_bytes(torrent_bytes)
                    ad_name = torrent_name or hint_name or "Fichier.torrent"
                    ad_data = await alldebrid_upload_file(client, f"{ad_name}.torrent", torrent_bytes)
                    ad_id = ad_data.get("id")
                    if str(ad_id).isdigit():
                        ad_id = int(ad_id)
                    real_hash = str(ad_data.get("hash") or "").strip().lower()
                    if real_hash:
                        info_hash = real_hash

                    parsed_files = parse_torrent_files(torrent_bytes)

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
                            "transfer_mode": transfer_mode,
                            "save_path": str(effective_save_dir),
                            "content_path": str(effective_save_dir / sanitize_filename(ad_name)),
                            "linked_paths": [],
                            "size": int(ad_data.get("size") or 0),
                            "progress": 0.0,
                            "state": "downloading",
                            "added_on": int(time.time()),
                            "completion_on": -1,
                            "deleted_on_ad": False,
                            "missing_count": 0,
                            "is_ddl": False,
                            "subfolder_mode": sub_mode,
                            "custom_subfolder": clean_custom,
                            "subfolder_resolved": sub_resolved,
                        }
                        if len(parsed_files) > 1:
                            entry_dict["folder_files"] = parsed_files
                        torrents_db[info_hash] = entry_dict
                        save_state()
                    added_items.append({"hash": info_hash, "name": ad_name, "type": "torrent"})

                # 3. Liens DDL directs (Rapidgator, etc.)
                else:
                    info_hash = hashlib.sha1(raw_url.encode("utf-8")).hexdigest()
                    raw_fname = Path(raw_url.split("?")[0]).name or hint_name or "fichier_ddl"
                    clean_item_name = sanitize_filename(hint_name or raw_fname) or "fichier_ddl"
                    if cat in ("direct", "torrent-direct", "ddl", ""):
                        ddl_save_dir = get_ddl_download_dir()
                    else:
                        ddl_save_dir = save_dir

                    async with state_lock:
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
                            "content_path": str(effective_ddl_dir / sanitize_filename(raw_fname)),
                            "linked_paths": [],
                            "size": 0,
                            "progress": 0.0,
                            "state": "resolving",
                            "added_on": int(time.time()),
                            "completion_on": -1,
                            "deleted_on_ad": False,
                            "missing_count": 0,
                            "is_ddl": True,
                            "original_url": raw_url,
                            "password": "",
                            "download_url": "",
                            "error_msg": "",
                            "subfolder_mode": sub_mode,
                            "custom_subfolder": clean_custom,
                            "subfolder_resolved": sub_resolved,
                        }
                        save_state()
                    added_items.append({"hash": info_hash, "name": hint_name or raw_fname, "type": "ddl"})

            except Exception as exc:
                logger.error(f"Erreur ajout Finder vers OmniSym pour '{raw_url[:60]}' : {exc}")
                errors.append(f"{raw_url[:60]}... : {exc}")

    if not added_items and errors:
        return JSONResponse({"status": "error", "message": "; ".join(errors)}, status_code=400)

    logger.info(f"Finder: {len(added_items)} élément(s) transféré(s) vers la file OmniSym.")
    return JSONResponse(
        {
            "status": "ok",
            "count": len(added_items),
            "items": added_items,
            "errors": errors,
            "message": f"{len(added_items)} téléchargement(s) ajouté(s) à OmniSym avec succès !",
        }
    )
