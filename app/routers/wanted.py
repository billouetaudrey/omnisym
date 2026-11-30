import asyncio
import os
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple

import httpx
from fastapi import APIRouter, Body, HTTPException, Query, Response
from fastapi.responses import JSONResponse

from app.config import logger
from app.state import get_arr_instances, settings_db

router = APIRouter(prefix="/api/wanted", tags=["wanted"])


def _find_instance(instance_name: Optional[str] = None, instance_type: Optional[str] = None) -> Optional[Dict[str, str]]:
    instances = get_arr_instances()
    if not instances:
        return None
    if instance_name:
        for inst in instances:
            if inst.get("name", "").strip().lower() == instance_name.strip().lower():
                return inst
    if instance_type:
        for inst in instances:
            if inst.get("type", "").strip().lower() == instance_type.strip().lower():
                return inst
    return instances[0] if instances else None


@router.get("/instances")
async def get_instances():
    """Retourne la liste des instances *arr configurées ainsi que l'instance par défaut."""
    instances = get_arr_instances()
    safe_list = []
    for idx, inst in enumerate(instances):
        safe_list.append({
            "id": f"{inst.get('type', 'arr')}_{idx}",
            "type": inst.get("type", "arr").lower(),
            "name": inst.get("name") or inst.get("type", "arr").capitalize(),
            "url": inst.get("url", ""),
            "has_key": bool(inst.get("api_key", "").strip()),
        })
    default_inst = settings_db.get("wanted_default_instance", "all")
    return JSONResponse({"instances": safe_list, "default_instance": default_inst})


@router.post("/resync")
async def resync_wanted_instances(payload: Dict[str, Any] = Body(default={})):
    """
    Force les applications *arr à recalculer/rafraîchir l'état de leurs téléchargements et médias manquants.
    Exécute 'RefreshMonitoredDownloads' sur les instances ciblées.
    """
    target_name = payload.get("instance")
    all_instances = get_arr_instances()
    targets = []
    if target_name and target_name.strip().lower() not in ("all", "*", ""):
        inst = next((i for i in all_instances if i.get("name", "").strip().lower() == target_name.strip().lower()), None)
        if inst:
            targets.append(inst)
    if not targets:
        targets = all_instances

    refreshed = 0
    errors = []

    async with httpx.AsyncClient(timeout=15.0) as client:
        for inst in targets:
            a_url = inst.get("url", "").rstrip("/")
            a_key = inst.get("api_key", "").strip()
            a_name = inst.get("name") or "arr"
            a_type = inst.get("type", "radarr").lower()
            if not a_url or not a_key:
                continue

            cmd_url = f"{a_url}/api/v1/command" if a_type in ("lidarr", "readarr") else f"{a_url}/api/v3/command"
            cmd_payload = {"name": "RefreshMonitoredDownloads"}

            try:
                r = await client.post(cmd_url, headers={"X-Api-Key": a_key}, json=cmd_payload)
                if r.status_code in (200, 201):
                    refreshed += 1
                    logger.info(f"Wanted: RefreshMonitoredDownloads déclenché avec succès sur {a_name}")
                else:
                    errors.append(f"{a_name}: HTTP {r.status_code}")
            except Exception as e:
                errors.append(f"{a_name}: {e}")

    # Petit temps de pause pour laisser les services *arr lancer leur tâche de fond
    await asyncio.sleep(0.8)

    return JSONResponse({
        "status": "ok" if not errors else "partial",
        "refreshed": refreshed,
        "errors": errors,
        "message": f"Resynchronisation déclenchée sur {refreshed} instance(s)."
    })


@router.get("/items")
async def get_wanted_items(
    instance: Optional[str] = Query(None, description="Nom de l'instance ou 'all'"),
    filter_type: str = Query("missing", description="'missing' ou 'cutoff'"),
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
    search: Optional[str] = Query(None, description="Filtre textuel"),
):
    """
    Récupère les éléments manquants (ou cutoff unmet) depuis une ou toutes les instances.
    """
    all_instances = get_arr_instances()
    if not all_instances:
        return JSONResponse({"records": [], "total_records": 0, "page": page, "page_size": page_size, "instances": []})

    target_instances: List[Dict[str, str]] = []
    if instance and instance.strip().lower() not in ("all", "*", ""):
        inst = next((i for i in all_instances if i.get("name", "").strip().lower() == instance.strip().lower()), None)
        if inst:
            target_instances.append(inst)
    if not target_instances:
        target_instances = all_instances

    records: List[Dict[str, Any]] = []
    total_found = 0

    async with httpx.AsyncClient(timeout=15.0) as client:
        # Interrogation asynchrone en parallèle des instances cibles
        async def fetch_from_instance(inst: Dict[str, str]) -> Tuple[List[Dict[str, Any]], int]:
            a_type = inst.get("type", "radarr").lower()
            a_name = inst.get("name") or a_type.capitalize()
            a_url = inst.get("url", "").rstrip("/")
            a_key = inst.get("api_key", "").strip()

            if not a_url or not a_key:
                return [], 0

            endpoint_type = "cutoff" if filter_type == "cutoff" else "missing"
            sub_records: List[Dict[str, Any]] = []
            inst_total = 0

            # Si une seule instance sans recherche textuelle, on pagine directement via l'API *arr
            if len(target_instances) == 1 and not search:
                fetch_page = page
                fetch_page_size = page_size
            else:
                # Si multi-instances ou recherche textuelle, on récupère un bloc plus large pour filtrer/agréger
                fetch_page = 1
                fetch_page_size = max(page * page_size, 100)

            try:
                if a_type in ("radarr",):
                    # Radarr v3: /api/v3/wanted/missing ou /api/v3/wanted/cutoff
                    url = f"{a_url}/api/v3/wanted/{endpoint_type}?page={fetch_page}&pageSize={fetch_page_size}&sortKey=title&sortDir=ascending"
                    r = await client.get(url, headers={"X-Api-Key": a_key})
                    if r.status_code == 200:
                        data = r.json()
                        inst_total = int(data.get("totalRecords", 0))
                        raw_items = data.get("records", [])
                        for item in raw_items:
                            title = item.get("title", "")
                            year = item.get("year")
                            poster = ""
                            cover_path = ""
                            for img in item.get("images", []):
                                if img.get("coverType") == "poster":
                                    poster = img.get("remoteUrl") or ""
                                    cover_path = img.get("url") or ""
                                    break
                            if not poster and cover_path:
                                poster = f"/api/wanted/poster?instance={urllib.parse.quote(a_name)}&cover_path={urllib.parse.quote(cover_path)}"

                            imdb_id = (item.get("imdbId") or "").strip()
                            tmdb_id = item.get("tmdbId") or ""
                            m_id = item.get("id")

                            ddl_query = f"{title} {year}".strip() if year else title

                            sub_records.append({
                                "id": m_id,
                                "raw_id": m_id,
                                "instance_name": a_name,
                                "instance_type": "radarr",
                                "instance_url": a_url,
                                "title": title,
                                "sub_title": f"{year}" if year else "",
                                "year": year,
                                "season_number": None,
                                "episode_number": None,
                                "overview": item.get("overview") or "",
                                "poster_url": poster,
                                "status_type": endpoint_type,
                                "has_file": item.get("hasFile", False),
                                "monitored": item.get("monitored", True),
                                "air_date": item.get("physicalRelease") or item.get("inCinemas") or "",
                                "imdb_id": imdb_id,
                                "tmdb_id": tmdb_id,
                                "tvdb_id": "",
                                "ddl_query": ddl_query,
                                "search_type": "movie",
                                "arr_web_url": f"{a_url}/movie/{item.get('titleSlug') or m_id}",
                            })

                elif a_type in ("sonarr",):
                    # Sonarr v3: /api/v3/wanted/missing ou /api/v3/wanted/cutoff avec includeSeries=true
                    url = f"{a_url}/api/v3/wanted/{endpoint_type}?page={fetch_page}&pageSize={fetch_page_size}&sortKey=airDateUtc&sortDirection=descending&includeSeries=true"
                    r = await client.get(url, headers={"X-Api-Key": a_key})
                    if r.status_code == 200:
                        data = r.json()
                        inst_total = int(data.get("totalRecords", 0))
                        raw_items = data.get("records", [])
                        for item in raw_items:
                            series = item.get("series") or {}
                            series_title = series.get("title", "")
                            series_id = item.get("seriesId") or series.get("id")
                            ep_title = item.get("title", "")
                            season_num = item.get("seasonNumber")
                            ep_num = item.get("episodeNumber")

                            tag_str = ""
                            if season_num is not None and ep_num is not None:
                                tag_str = f"S{season_num:02d}E{ep_num:02d}"

                            poster = ""
                            cover_path = ""
                            for img in series.get("images", []):
                                if img.get("coverType") == "poster":
                                    poster = img.get("remoteUrl") or ""
                                    cover_path = img.get("url") or ""
                                    break
                            if not poster and cover_path:
                                poster = f"/api/wanted/poster?instance={urllib.parse.quote(a_name)}&cover_path={urllib.parse.quote(cover_path)}"

                            imdb_id = (series.get("imdbId") or "").strip()
                            tvdb_id = series.get("tvdbId") or item.get("tvdbId") or ""
                            ep_id = item.get("id")

                            sub_info = f"{tag_str} - {ep_title}" if tag_str and ep_title else (tag_str or ep_title)
                            ddl_query = f"{series_title} {tag_str}".strip() if tag_str else series_title

                            sub_records.append({
                                "id": ep_id,
                                "raw_id": ep_id,
                                "series_id": series_id,
                                "instance_name": a_name,
                                "instance_type": "sonarr",
                                "instance_url": a_url,
                                "title": series_title,
                                "sub_title": sub_info,
                                "year": series.get("year"),
                                "season_number": season_num,
                                "episode_number": ep_num,
                                "overview": item.get("overview") or series.get("overview") or "",
                                "poster_url": poster,
                                "status_type": endpoint_type,
                                "has_file": item.get("hasFile", False),
                                "monitored": item.get("monitored", True),
                                "air_date": item.get("airDate") or "",
                                "imdb_id": imdb_id,
                                "tmdb_id": "",
                                "tvdb_id": tvdb_id,
                                "ddl_query": ddl_query,
                                "search_type": "episode",
                                "arr_web_url": f"{a_url}/series/{series.get('titleSlug') or series_id}",
                            })

                elif a_type in ("whisparr",):
                    # Whisparr peut être soit movie-based soit series/scene-based (avec includeSeries=true)
                    url = f"{a_url}/api/v3/wanted/{endpoint_type}?page={fetch_page}&pageSize={fetch_page_size}&includeSeries=true"
                    r = await client.get(url, headers={"X-Api-Key": a_key})
                    if r.status_code == 200:
                        data = r.json()
                        inst_total = int(data.get("totalRecords", 0))
                        raw_items = data.get("records", [])
                        for item in raw_items:
                            m_id = item.get("id")
                            series = item.get("series") or {}
                            is_scene = "seriesId" in item or "seasonNumber" in item or bool(series)
                            title = item.get("title", "")
                            series_title = series.get("title", "")
                            actors = [a.get("name") for a in item.get("actors", []) if a.get("name")]
                            actors_str = ", ".join(actors[:3]) if actors else ""

                            poster = ""
                            cover_path = ""
                            # 1. Chercher dans les images de l'élément
                            for img in item.get("images", []):
                                if img.get("coverType") in ("poster", "cover"):
                                    poster = img.get("remoteUrl") or ""
                                    cover_path = img.get("url") or ""
                                    break
                            # 2. Si non trouvé, chercher dans les images de la série/studio parente
                            if not poster and series:
                                for img in series.get("images", []):
                                    if img.get("coverType") in ("poster", "cover"):
                                        poster = img.get("remoteUrl") or ""
                                        cover_path = img.get("url") or ""
                                        break

                            if not poster and cover_path:
                                poster = f"/api/wanted/poster?instance={urllib.parse.quote(a_name)}&cover_path={urllib.parse.quote(cover_path)}"

                            display_title = f"{series_title} - {title}" if (series_title and series_title != title) else title
                            sub_info = actors_str or (f"Sortie : {item.get('releaseDate', '')}")
                            ddl_query = f"{series_title} {title}".strip() if series_title else title
                            series_id = item.get("seriesId") or series.get("id")
                            site_slug = series.get("titleSlug") or series_id or item.get("titleSlug") or m_id
                            web_url = f"{a_url}/site/{site_slug}" if site_slug else a_url

                            sub_records.append({
                                "id": m_id,
                                "raw_id": m_id,
                                "series_id": series_id,
                                "instance_name": a_name,
                                "instance_type": "whisparr",
                                "instance_url": a_url,
                                "title": display_title,
                                "sub_title": sub_info,
                                "year": item.get("year") or series.get("year"),
                                "season_number": item.get("seasonNumber"),
                                "episode_number": item.get("episodeNumber"),
                                "overview": item.get("overview") or series.get("overview") or "",
                                "poster_url": poster,
                                "status_type": endpoint_type,
                                "has_file": item.get("hasFile", False),
                                "monitored": item.get("monitored", True),
                                "air_date": item.get("releaseDate") or "",
                                "imdb_id": "",
                                "tmdb_id": "",
                                "tvdb_id": item.get("tvdbId") or series.get("tvdbId") or "",
                                "ddl_query": ddl_query,
                                "search_type": "scene" if is_scene else "movie",
                                "arr_web_url": web_url,
                            })

                elif a_type in ("lidarr",):
                    # Lidarr v1: /api/v1/wanted/missing?includeArtist=true
                    url = f"{a_url}/api/v1/wanted/{endpoint_type}?page={fetch_page}&pageSize={fetch_page_size}&includeArtist=true"
                    r = await client.get(url, headers={"X-Api-Key": a_key})
                    if r.status_code == 200:
                        data = r.json()
                        inst_total = int(data.get("totalRecords", 0))
                        raw_items = data.get("records", [])
                        for item in raw_items:
                            artist = item.get("artist") or {}
                            artist_name = artist.get("artistName", "")
                            album_title = item.get("title", "")
                            m_id = item.get("id")

                            poster = ""
                            for img in item.get("images", []) or artist.get("images", []):
                                if img.get("coverType") in ("cover", "poster"):
                                    poster = img.get("remoteUrl") or ""
                                    break

                            sub_records.append({
                                "id": m_id,
                                "raw_id": m_id,
                                "instance_name": a_name,
                                "instance_type": "lidarr",
                                "instance_url": a_url,
                                "title": album_title,
                                "sub_title": artist_name,
                                "year": item.get("releaseDate", "")[:4] if item.get("releaseDate") else None,
                                "season_number": None,
                                "episode_number": None,
                                "overview": item.get("overview") or "",
                                "poster_url": poster,
                                "status_type": endpoint_type,
                                "has_file": False,
                                "monitored": item.get("monitored", True),
                                "air_date": item.get("releaseDate") or "",
                                "imdb_id": "",
                                "tmdb_id": "",
                                "tvdb_id": "",
                                "ddl_query": f"{artist_name} {album_title}".strip(),
                                "search_type": "album",
                                "arr_web_url": f"{a_url}",
                            })

                elif a_type in ("readarr",):
                    # Readarr v1: /api/v1/wanted/missing?includeAuthor=true
                    url = f"{a_url}/api/v1/wanted/{endpoint_type}?page={fetch_page}&pageSize={fetch_page_size}&includeAuthor=true"
                    r = await client.get(url, headers={"X-Api-Key": a_key})
                    if r.status_code == 200:
                        data = r.json()
                        inst_total = int(data.get("totalRecords", 0))
                        raw_items = data.get("records", [])
                        for item in raw_items:
                            author = item.get("author") or {}
                            author_name = author.get("authorName", "")
                            book_title = item.get("title", "")
                            m_id = item.get("id")

                            poster = ""
                            for img in item.get("images", []):
                                if img.get("coverType") in ("cover", "poster"):
                                    poster = img.get("remoteUrl") or ""
                                    break

                            sub_records.append({
                                "id": m_id,
                                "raw_id": m_id,
                                "instance_name": a_name,
                                "instance_type": "readarr",
                                "instance_url": a_url,
                                "title": book_title,
                                "sub_title": author_name,
                                "year": item.get("releaseDate", "")[:4] if item.get("releaseDate") else None,
                                "season_number": None,
                                "episode_number": None,
                                "overview": item.get("overview") or "",
                                "poster_url": poster,
                                "status_type": endpoint_type,
                                "has_file": False,
                                "monitored": item.get("monitored", True),
                                "air_date": item.get("releaseDate") or "",
                                "imdb_id": "",
                                "tmdb_id": "",
                                "tvdb_id": "",
                                "ddl_query": f"{author_name} {book_title}".strip(),
                                "search_type": "book",
                                "arr_web_url": f"{a_url}",
                            })

            except Exception as e:
                logger.warning(f"Wanted: Erreur interrogation {a_name} ({a_url}): {e}")

            if inst_total == 0 and sub_records:
                inst_total = len(sub_records)
            return sub_records, inst_total

        results = await asyncio.gather(*(fetch_from_instance(i) for i in target_instances))
        total_from_arrs = 0
        for r_list, inst_tot in results:
            records.extend(r_list)
            total_from_arrs += inst_tot

    # 1. Si recherche textuelle demandée par l'utilisateur
    if search and search.strip():
        q_lower = search.strip().lower()
        filtered = [
            r for r in records
            if q_lower in r["title"].lower()
            or q_lower in r.get("sub_title", "").lower()
            or q_lower in r.get("overview", "").lower()
        ]
        total_found = len(filtered)
        start = (page - 1) * page_size
        paged_records = filtered[start : start + page_size]
    elif len(target_instances) == 1:
        # Instance unique sans recherche textuelle :
        # records est déjà exactement la page demandée issue directement du service *arr
        paged_records = records
        total_found = total_from_arrs or len(records)
    else:
        # Multi-instances ("Toutes les instances") sans recherche textuelle :
        total_found = total_from_arrs or len(records)
        start = (page - 1) * page_size
        paged_records = records[start : start + page_size]

    return JSONResponse({
        "records": paged_records,
        "total_records": total_found,
        "page": page,
        "page_size": page_size,
        "instances": [i.get("name") for i in target_instances],
    })


@router.post("/search")
async def trigger_wanted_search(payload: Dict[str, Any] = Body(...)):
    """
    Déclenche l'ordre de recherche automatique sur l'instance *arr cible.
    Payload: { "instance_name": str, "instance_type": str, "item_id": int, "search_type": str }
    """
    inst_name = payload.get("instance_name", "")
    inst_type = payload.get("instance_type", "")
    item_id = payload.get("item_id")
    search_type = payload.get("search_type", "")

    if not item_id:
        raise HTTPException(status_code=400, detail="item_id requis")

    inst = _find_instance(inst_name, inst_type)
    if not inst:
        raise HTTPException(status_code=404, detail=f"Instance {inst_name or inst_type} introuvable.")

    a_url = inst.get("url", "").rstrip("/")
    a_key = inst.get("api_key", "").strip()
    a_type = inst.get("type", inst_type).lower()

    if not a_url or not a_key:
        raise HTTPException(status_code=400, detail=f"URL ou Clé API manquante pour {inst.get('name')}")

    cmd_payload = {}
    cmd_url = f"{a_url}/api/v3/command"

    if a_type == "radarr":
        cmd_payload = {"name": "MoviesSearch", "movieIds": [int(item_id)]}
    elif a_type == "sonarr":
        if search_type == "series":
            cmd_payload = {"name": "SeriesSearch", "seriesId": int(item_id)}
        else:
            cmd_payload = {"name": "EpisodeSearch", "episodeIds": [int(item_id)]}
    elif a_type == "whisparr":
        if search_type in ("scene", "episode"):
            cmd_payload = {"name": "EpisodeSearch", "episodeIds": [int(item_id)]}
        else:
            cmd_payload = {"name": "MoviesSearch", "movieIds": [int(item_id)]}
    elif a_type == "lidarr":
        cmd_url = f"{a_url}/api/v1/command"
        cmd_payload = {"name": "AlbumSearch", "albumIds": [int(item_id)]}
    elif a_type == "readarr":
        cmd_url = f"{a_url}/api/v1/command"
        cmd_payload = {"name": "BookSearch", "bookIds": [int(item_id)]}
    else:
        cmd_payload = {"name": "EpisodeSearch" if "episode" in search_type else "MoviesSearch", "movieIds": [int(item_id)]}

    async with httpx.AsyncClient(timeout=20.0) as client:
        try:
            r = await client.post(cmd_url, headers={"X-Api-Key": a_key}, json=cmd_payload)
            if r.status_code in (200, 201):
                logger.info(f"Wanted: Recherche lancée sur {inst.get('name')} pour l'ID {item_id} (Commande {cmd_payload.get('name')})")
                return JSONResponse({"status": "ok", "message": f"Recherche lancée avec succès sur {inst.get('name')}", "data": r.json()})
            else:
                # Si Whisparr a échoué avec MoviesSearch, tenter EpisodeSearch
                if a_type == "whisparr" and cmd_payload.get("name") == "MoviesSearch":
                    r2 = await client.post(cmd_url, headers={"X-Api-Key": a_key}, json={"name": "EpisodeSearch", "episodeIds": [int(item_id)]})
                    if r2.status_code in (200, 201):
                        return JSONResponse({"status": "ok", "message": f"Recherche lancée sur {inst.get('name')}", "data": r2.json()})

                logger.warning(f"Wanted: Échec commande {inst.get('name')} (statut {r.status_code}): {r.text}")
                return JSONResponse({"status": "error", "message": f"Échec *arr ({r.status_code}): {r.text[:200]}"}, status_code=r.status_code)
        except Exception as e:
            logger.error(f"Wanted: Erreur déclenchement recherche {inst.get('name')}: {e}")
            raise HTTPException(status_code=500, detail=str(e))


@router.post("/search-batch")
async def trigger_wanted_search_batch(payload: Dict[str, Any] = Body(...)):
    """
    Déclenche la recherche sur un lot d'éléments.
    Payload: { "items": [ { "instance_name": str, "instance_type": str, "item_id": int, "search_type": str }, ... ] }
    """
    items = payload.get("items", [])
    if not items or not isinstance(items, list):
        raise HTTPException(status_code=400, detail="Liste 'items' requise.")

    # Regrouper par instance pour optimiser les appels d'API
    grouped: Dict[str, Dict[str, Any]] = {}
    for it in items:
        iname = it.get("instance_name") or it.get("instance_type") or "arr"
        if iname not in grouped:
            grouped[iname] = {
                "instance": _find_instance(it.get("instance_name"), it.get("instance_type")),
                "movie_ids": [],
                "episode_ids": [],
                "album_ids": [],
                "book_ids": [],
            }
        stype = it.get("search_type", "")
        item_id = int(it.get("item_id", 0))
        if not item_id:
            continue

        itype = (grouped[iname]["instance"] or {}).get("type", "").lower()
        if itype == "radarr":
            grouped[iname]["movie_ids"].append(item_id)
        elif itype == "sonarr":
            grouped[iname]["episode_ids"].append(item_id)
        elif itype == "whisparr":
            if stype in ("scene", "episode"):
                grouped[iname]["episode_ids"].append(item_id)
            else:
                grouped[iname]["movie_ids"].append(item_id)
        elif itype == "lidarr":
            grouped[iname]["album_ids"].append(item_id)
        elif itype == "readarr":
            grouped[iname]["book_ids"].append(item_id)
        else:
            grouped[iname]["movie_ids"].append(item_id)

    launched = 0
    errors = []

    async with httpx.AsyncClient(timeout=25.0) as client:
        for iname, group in grouped.items():
            inst = group["instance"]
            if not inst:
                errors.append(f"Instance {iname} introuvable")
                continue
            a_url = inst.get("url", "").rstrip("/")
            a_key = inst.get("api_key", "").strip()
            a_type = inst.get("type", "").lower()

            if not a_url or not a_key:
                errors.append(f"Clé API ou URL manquante pour {iname}")
                continue

            commands = []
            if group["movie_ids"]:
                commands.append((f"{a_url}/api/v3/command", {"name": "MoviesSearch", "movieIds": group["movie_ids"]}))
            if group["episode_ids"]:
                commands.append((f"{a_url}/api/v3/command", {"name": "EpisodeSearch", "episodeIds": group["episode_ids"]}))
            if group["album_ids"]:
                commands.append((f"{a_url}/api/v1/command", {"name": "AlbumSearch", "albumIds": group["album_ids"]}))
            if group["book_ids"]:
                commands.append((f"{a_url}/api/v1/command", {"name": "BookSearch", "bookIds": group["book_ids"]}))

            for url, cmd in commands:
                try:
                    r = await client.post(url, headers={"X-Api-Key": a_key}, json=cmd)
                    if r.status_code in (200, 201):
                        launched += len(cmd.get("movieIds") or cmd.get("episodeIds") or cmd.get("albumIds") or cmd.get("bookIds") or [1])
                    else:
                        errors.append(f"{iname}: {r.status_code} {r.text[:100]}")
                except Exception as e:
                    errors.append(f"{iname}: {e}")

    return JSONResponse({
        "status": "ok" if not errors else "partial",
        "launched": launched,
        "errors": errors,
    })


@router.get("/poster")
async def proxy_poster(
    instance: str = Query(...),
    cover_path: str = Query(...),
):
    """
    Proxy pour servir les affiches stockées localement sur les instances *arr.
    Permet à l'UI d'afficher les affiches même si le client web n'a pas accès direct aux instances arr.
    """
    inst = _find_instance(instance)
    if not inst:
        raise HTTPException(status_code=404, detail="Instance introuvable")

    a_url = inst.get("url", "").rstrip("/")
    a_key = inst.get("api_key", "").strip()

    if not cover_path.startswith("/"):
        cover_path = f"/{cover_path}"

    target_url = f"{a_url}{cover_path}"

    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            r = await client.get(target_url, headers={"X-Api-Key": a_key})
            if r.status_code == 200:
                media_type = r.headers.get("Content-Type", "image/jpeg")
                return Response(content=r.content, media_type=media_type, headers={"Cache-Control": "public, max-age=86400"})
            else:
                raise HTTPException(status_code=r.status_code, detail="Affiche non trouvée")
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Erreur proxy affiche: {e}")
