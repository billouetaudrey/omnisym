import asyncio
import html
import json
import os
import re
import time
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx

from app.config import STATE_FILE, logger
from app.state import get_arr_instances, get_services_config, resolve_service, settings_db, state_lock, torrents_db

SCANNER_CACHE_FILE = Path(os.getenv("SCANNER_CACHE_FILE") or (STATE_FILE.parent / "scanner_cache.json"))


def is_category_in_scan_paths(category: str, scan_paths: List[Path]) -> bool:
    """
    Vérifie si une catégorie ou un service appartient aux dossiers de médiathèque scannés.
    - Exclut les services de téléchargement brut hors médiathèque (whisparr, tv-whisparr, torrent-direct, direct).
    - Vérifie si le dossier cible d'un service correspond à l'un des scan_paths.
    """
    cat = (category or "").strip().lower()
    if not cat:
        return True
    if cat in ("whisparr", "tv-whisparr", "torrent-direct", "direct"):
        return False
    try:
        svcs = get_services_config()
        mode, target_dir = resolve_service(cat)
        target_resolved = target_dir.resolve()
        is_in_scan = any(
            target_resolved == sp or target_resolved.is_relative_to(sp) or sp.is_relative_to(target_resolved)
            for sp in scan_paths
        )
        if not is_in_scan and mode == "download":
            return False
        if not is_in_scan and cat not in ("radarr", "sonarr", "tv-sonarr", "prowlarr"):
            return False
    except Exception:
        pass
    return True


def simplify_name(name: str) -> str:
    name_lower = name.strip().lower()
    for ext in (".mkv", ".mp4", ".avi", ".ts", ".wmv", ".m4v", ".mov"):
        if name_lower.endswith(ext):
            name_lower = name_lower[: -len(ext)]
            break
    return re.sub(r"[^a-z0-9]", "", name_lower)


def normalize_filename(filename: str) -> str:
    name = urllib.parse.unquote(filename)
    name = html.unescape(name)

    # Nettoyage des extensions courantes
    for ext in (".mkv", ".mp4", ".avi", ".ts", ".wmv", ".m4v", ".mov", ".iso"):
        if name.lower().endswith(ext):
            name = name[:-len(ext)]
            break

    # Remplacer les séparateurs de release par des espaces
    clean = re.sub(r"[._\-]", " ", name)
    clean = re.sub(r"\s+", " ", clean).strip()

    # 1. Vérifier si un motif Saison / Épisode est présent (prioritaire pour les séries)
    # Ex: S01E02, S01, S1, S01-S03, Saison 01, Saison 1, Season 1, Season 01
    se_match = re.search(
        r"^(.*?)\b(?:(s\d{1,2}(?:(?:e|ep)\d{1,3}(?:[e\-]\d{1,3})?|[\-–]s?\d{1,2})?)|(?:saison|season)\s*(\d{1,2}(?:[\-–]\d{1,2})?))\b",
        clean,
        flags=re.IGNORECASE,
    )
    if se_match:
        prefix = se_match.group(1).strip()
        if se_match.group(2):
            se_raw = se_match.group(2).upper()
            m_s = re.match(r"^S(\d+)(?:E(\d+))?$", se_raw)
            if m_s:
                s_val = int(m_s.group(1))
                if m_s.group(2):
                    e_val = int(m_s.group(2))
                    se_tag = f"S{s_val:02d}E{e_val:02d}"
                else:
                    se_tag = f"S{s_val:02d}"
            else:
                se_tag = se_raw
        else:
            s_val = se_match.group(3)
            if s_val.isdigit():
                se_tag = f"S{int(s_val):02d}"
            else:
                se_tag = f"S{s_val}"

        prefix = re.sub(r"[^\w\s]", " ", prefix)
        prefix = re.sub(r"\s+", " ", prefix).strip()
        result = f"{prefix} {se_tag}".strip()
        return result.title() if result else filename

    # 2. Si pas de saison, chercher l'année pour les films (ex: Inception 2010)
    m_year = re.search(r"^(.*?)\b(19\d{2}|20\d{2})\b", clean, flags=re.IGNORECASE)
    if m_year:
        title = m_year.group(1).strip()
        year = m_year.group(2)
        title = re.sub(r"[^\w\s]", " ", title)
        title = re.sub(r"\s+", " ", title).strip()
        if title:
            return f"{title} {year}".title()

    # 3. Fallback : nettoyage des tags de qualité / release
    tags = [
        "mkv", "mp4", "avi", "1080p", "720p", "2160p", "4k", "uhd", "web", "webrip", "webdl",
        "bluray", "remux", "multi", "french", "vff", "vfq", "vostfr", "x265", "h265", "hevc",
        "truefrench", "proper", "repack", "ac3", "dts", "eac3", "x264", "h264", "hdlight"
    ]
    regex = r"\b(" + "|".join(tags) + r")\b"
    clean = re.sub(regex, " ", clean, flags=re.IGNORECASE)
    clean = re.sub(r"[^\w\s]", " ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean.title() if clean else filename


class ScannerService:
    def __init__(self):
        self.status: str = "idle"  # idle, scanning, ready, error
        self.last_update: int = 0
        self.error_msg: str = ""
        self.local_cache: Dict[str, List[str]] = {}
        self.dead_symlinks: List[Dict[str, Any]] = []
        self.grouped_magnets: Dict[str, List[Dict[str, Any]]] = {}
        self.total_magnets: int = 0
        self.stats: Dict[str, int] = {
            "dead_symlinks": 0,
            "total_magnets": 0,
            "duplicates": 0,
            "unlinked": 0,
            "api_dead": 0,
            "local_links": 0,
        }
        self.progress: Dict[str, Any] = {
            "stage": "",
            "percent": 0,
            "files_scanned": 0,
            "dead_found": 0,
            "current_folder": "",
        }
        self._pending_scan: bool = False
        self._last_scan_end: float = 0.0
        self._min_cooldown: float = 45.0
        self._debounce_task: Optional[asyncio.Task] = None
        self._stop_requested: bool = False
        self._current_scan_task: Optional[asyncio.Task] = None
        self.dir_mtimes: Dict[str, float] = {}
        self.dir_subdirs: Dict[str, List[str]] = {}
        self.file_sizes: Dict[str, int] = {}
        self.file_entries: Dict[str, List[Dict[str, Any]]] = {}
        self.torrent_categories: Dict[str, str] = {}
        self._load_cache()
        if self.last_update and self._last_scan_end == 0.0:
            self._last_scan_end = float(self.last_update)

    def _load_cache(self) -> None:
        if SCANNER_CACHE_FILE.exists():
            try:
                with open(SCANNER_CACHE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    saved_status = data.get("status", "idle")
                    # Ne jamais rester bloqué sur "scanning" après un redémarrage
                    self.status = "ready" if saved_status == "ready" else "idle"
                    self.last_update = data.get("last_update", 0)
                    self.local_cache = data.get("local_cache", {})
                    self.dead_symlinks = data.get("dead_symlinks", [])
                    self.grouped_magnets = data.get("grouped_magnets", {})
                    # Compatibilité ascendante : s'assurer des champs d'identification média
                    for d in self.dead_symlinks:
                        d.setdefault("imdb_id", "")
                        d.setdefault("tvdb_id", "")
                        d.setdefault("tmdb_id", "")
                    for mags in self.grouped_magnets.values():
                        for m in mags:
                            m.setdefault("imdb_id", "")
                            m.setdefault("tvdb_id", "")
                            m.setdefault("tmdb_id", "")
                    self.total_magnets = data.get("total_magnets", 0)
                    self.stats = data.get("stats", self.stats)
                    self.dir_mtimes = data.get("dir_mtimes", {})
                    self.dir_subdirs = data.get("dir_subdirs", {})
                    self.file_sizes = data.get("file_sizes", {})
                    self.file_entries = data.get("file_entries", {})
                    self.torrent_categories = data.get("torrent_categories", {})
            except Exception as e:
                logger.warning(f"Erreur chargement cache scanner : {e}")

    def _save_cache(self) -> None:
        try:
            SCANNER_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "status": "ready" if self.status == "ready" else "idle",
                "last_update": self.last_update,
                "local_cache": self.local_cache,
                "dead_symlinks": self.dead_symlinks,
                "grouped_magnets": self.grouped_magnets,
                "total_magnets": self.total_magnets,
                "stats": self.stats,
                "dir_mtimes": self.dir_mtimes,
                "dir_subdirs": self.dir_subdirs,
                "file_sizes": self.file_sizes,
                "file_entries": self.file_entries,
                "torrent_categories": self.torrent_categories,
            }
            tmp_cache = SCANNER_CACHE_FILE.with_suffix(".tmp")
            with open(tmp_cache, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False)
            os.replace(tmp_cache, SCANNER_CACHE_FILE)
        except Exception as e:
            logger.error(f"Erreur sauvegarde cache scanner : {e}")

    def _scan_filesystem_sync(
        self, scan_paths: List[Path], force_full: bool = False
    ) -> tuple[Dict[str, List[str]], List[Dict[str, Any]]]:
        t_fs_start = time.perf_counter()
        # 1. Charger la liste des magnets montés dans rclone en 0.3s (évite des milliers d'appels réseau)
        rclone_mount = Path(settings_db.get("rclone_mount_dir", "/mnt/alldebrid/magnets"))
        active_magnets: Set[str] = set()
        try:
            if rclone_mount.is_dir():
                active_magnets = set(os.listdir(rclone_mount))
        except Exception as e:
            logger.warning(f"Scanner: impossible de lister le dossier rclone {rclone_mount} : {e}")

        # Si un scan complet est forcé, vider le cache de répertoires
        if force_full:
            self.dir_mtimes.clear()
            self.dir_subdirs.clear()
            self.file_sizes.clear()
            self.file_entries.clear()

        reused_folders = 0
        updated_folders = 0
        seen_entries: Set[str] = set()
        scanned_roots: List[str] = []

        # 2. Parcours incrémental par horodatage (mtime)
        for f_idx, base_path in enumerate(scan_paths):
            if not base_path.is_dir() or not os.access(base_path, os.R_OK):
                continue

            scanned_roots.append(os.path.normpath(str(base_path)))
            folder_name = base_path.name
            self.progress["current_folder"] = folder_name
            self.progress["stage"] = f"Vérification des dossiers ({folder_name})..."

            try:
                with os.scandir(base_path) as it:
                    entries_list = list(it)

                total_entries = len(entries_list)
                for e_idx, entry in enumerate(entries_list):
                    if self._stop_requested:
                        logger.info("Scanner: arrêt anticipé (interruption demandée).")
                        break

                    if e_idx % 25 == 0:
                        pct = min(58, int(10 + (e_idx / max(1, total_entries)) * 48))
                        self.progress["percent"] = pct
                        self.progress["stage"] = f"Indexation {folder_name} ({e_idx}/{total_entries})..."

                    entry_path_str = entry.path

                    # Cas 1 : Sous-dossier (ex: dossier de film ou série)
                    if entry.is_dir(follow_symlinks=False):
                        seen_entries.add(entry_path_str)
                        try:
                            st = entry.stat(follow_symlinks=False)
                            mtime = st.st_mtime
                        except OSError:
                            continue

                        cached_mtime = self.dir_mtimes.get(entry_path_str, 0.0)
                        is_cached = not force_full and cached_mtime > 0 and entry_path_str in self.file_entries

                        # Vérifier les sous-dossiers immédiats (ex: Saison 02) sans scandir sur les dossiers déjà en cache sans sous-dossiers
                        if is_cached and mtime <= cached_mtime:
                            if entry_path_str in self.dir_subdirs:
                                subdirs_list = self.dir_subdirs[entry_path_str]
                                sub_changed = False
                                for sub_p in subdirs_list:
                                    try:
                                        sub_mtime = os.stat(sub_p, follow_symlinks=False).st_mtime
                                        if sub_mtime > cached_mtime:
                                            mtime = sub_mtime
                                            sub_changed = True
                                    except OSError:
                                        sub_changed = True
                                if not sub_changed:
                                    reused_folders += 1
                                    continue
                            else:
                                # Migration depuis un ancien cache sans dir_subdirs : une seule passe scandir
                                detected_subdirs: List[str] = []
                                try:
                                    with os.scandir(entry.path) as sub_it:
                                        for sub_entry in sub_it:
                                            if sub_entry.is_dir(follow_symlinks=False):
                                                detected_subdirs.append(sub_entry.path)
                                                try:
                                                    sub_mtime = sub_entry.stat(follow_symlinks=False).st_mtime
                                                    if sub_mtime > mtime:
                                                        mtime = sub_mtime
                                                except OSError:
                                                    pass
                                except OSError:
                                    pass
                                self.dir_subdirs[entry_path_str] = detected_subdirs
                                if mtime <= cached_mtime:
                                    reused_folders += 1
                                    continue

                        # Le dossier est nouveau ou modifié -> indexation de ses fichiers
                        updated_folders += 1
                        dir_items: List[Dict[str, Any]] = []
                        immediate_subdirs: List[str] = []
                        try:
                            for root, dirs, files in os.walk(entry.path, followlinks=False):
                                if self._stop_requested:
                                    break
                                rel = Path(root).relative_to(entry.path)
                                if len(rel.parts) == 0:
                                    for dname in dirs:
                                        dpath = os.path.join(root, dname)
                                        immediate_subdirs.append(dpath)
                                        try:
                                            dm = os.stat(dpath, follow_symlinks=False).st_mtime
                                            if dm > mtime:
                                                mtime = dm
                                        except OSError:
                                            pass
                                if len(rel.parts) > 4:
                                    dirs.clear()
                                    continue
                                for fname in files + dirs:
                                    fpath = Path(root) / fname
                                    fpath_str = str(fpath)
                                    is_link = fpath.is_symlink()
                                    target = ""
                                    if is_link:
                                        try:
                                            target = os.readlink(fpath)
                                        except OSError:
                                            target = ""

                                    simp_keys = [simplify_name(fname)]
                                    if target:
                                        simp_keys.append(simplify_name(Path(target).name))
                                        for part in Path(target).parts:
                                            pl = part.lower()
                                            if pl not in ("/", "mnt", "alldebrid", "magnets", "virtual", "medias", "films", "series"):
                                                simp_keys.append(simplify_name(part))

                                    dir_items.append({
                                        "path": fpath_str,
                                        "name": fname,
                                        "is_symlink": is_link,
                                        "target": target,
                                        "simp_keys": [k for k in set(simp_keys) if k],
                                    })
                        except Exception as e:
                            logger.warning(f"Scanner: erreur indexation dossier {entry_path_str} : {e}")

                        self.file_entries[entry_path_str] = dir_items
                        self.dir_mtimes[entry_path_str] = mtime
                        self.dir_subdirs[entry_path_str] = immediate_subdirs

                    # Cas 2 : Fichier direct à la racine
                    elif entry.is_file(follow_symlinks=False) or entry.is_symlink():
                        seen_entries.add(entry_path_str)
                        try:
                            st = entry.stat(follow_symlinks=False)
                            f_mtime = st.st_mtime
                            f_size = st.st_size
                        except OSError:
                            continue

                        if (
                            not force_full
                            and entry_path_str in self.file_entries
                            and self.dir_mtimes.get(entry_path_str, 0.0) == f_mtime
                            and self.file_sizes.get(entry_path_str, -1) == f_size
                        ):
                            reused_folders += 1
                            continue

                        updated_folders += 1
                        is_link = entry.is_symlink()
                        target = ""
                        if is_link:
                            try:
                                target = os.readlink(entry.path)
                            except OSError:
                                target = ""
                        simp_keys = [simplify_name(entry.name)]
                        if target:
                            simp_keys.append(simplify_name(Path(target).name))
                        self.file_entries[entry_path_str] = [{
                            "path": entry_path_str,
                            "name": entry.name,
                            "is_symlink": is_link,
                            "target": target,
                            "simp_keys": [k for k in set(simp_keys) if k],
                        }]
                        self.dir_mtimes[entry_path_str] = f_mtime
                        self.file_sizes[entry_path_str] = f_size

            except Exception as exc:
                logger.warning(f"Erreur lors du scan de {base_path} : {exc}")

        # Nettoyage des dossiers/fichiers supprimés sans stat() inutile sur FUSE
        if not self._stop_requested and scanned_roots:
            all_cached_dirs = list(self.file_entries.keys())
            for cdir in all_cached_dirs:
                norm_cdir = os.path.normpath(cdir)
                in_scanned_root = any(
                    norm_cdir.startswith(r + os.sep) or norm_cdir == r for r in scanned_roots
                )
                if in_scanned_root and cdir not in seen_entries:
                    self.file_entries.pop(cdir, None)
                    self.dir_mtimes.pop(cdir, None)
                    self.dir_subdirs.pop(cdir, None)
                    self.file_sizes.pop(cdir, None)

        # 3. Assembler le cache de recherche et valider les liens morts
        self.progress["stage"] = "Validation des liens symboliques..."
        self.progress["percent"] = 62

        cache: Dict[str, List[str]] = {}
        dead: List[Dict[str, Any]] = []

        def add_to_cache(key: str, p: str):
            if not key:
                return
            if key not in cache:
                cache[key] = []
            if p not in cache[key]:
                cache[key].append(p)

        dead_found = 0
        total_files = sum(len(items) for items in self.file_entries.values())
        rclone_parts = rclone_mount.parts

        for dir_path, items in self.file_entries.items():
            for item in items:
                p_str = item["path"]
                for sk in item["simp_keys"]:
                    add_to_cache(sk, p_str)

                # Validation rapide des liens morts
                if item["is_symlink"]:
                    target = item["target"]
                    is_dead = False
                    if not target:
                        is_dead = True
                    else:
                        t_parts = Path(target).parts
                        # Si le lien pointe vers rclone_mount (ex: /mnt/alldebrid/magnets/<release>/...)
                        if len(t_parts) > len(rclone_parts) and t_parts[:len(rclone_parts)] == rclone_parts:
                            magnet_folder_name = t_parts[len(rclone_parts)]
                            if active_magnets and magnet_folder_name not in active_magnets:
                                is_dead = True
                        else:
                            # Cible externe à rclone -> test exists
                            if not os.path.exists(p_str):
                                is_dead = True

                    if is_dead:
                        dead_found += 1
                        dead.append({
                            "path": p_str,
                            "filename": item["name"],
                            "target": target,
                            "media_type": "unknown",
                            "media_id": None,
                            "media_title": "",
                            "imdb_id": "",
                            "tvdb_id": "",
                            "tmdb_id": "",
                        })

        fs_duration = time.perf_counter() - t_fs_start
        self.progress["files_scanned"] = total_files
        self.progress["dead_found"] = dead_found
        self.progress["percent"] = 65
        logger.info(
            f"Scanner [Incrémental] : {total_files} fichiers indexés en {fs_duration:.2f}s "
            f"({reused_folders} éléments en cache réutilisés, {updated_folders} analysés). "
            f"{dead_found} lien(s) mort(s)."
        )
        return cache, dead

    async def _fetch_arr_media_index(self) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
        """
        Récupère et indexe les médias depuis Radarr / Sonarr / Whisparr.
        Retourne (by_path, by_simp):
        - by_path: chemin normalisé du média -> dictionnaire d'informations
        - by_simp: nom simplifié (et titre + année) -> dictionnaire d'informations
        """
        arr_instances = get_arr_instances()
        by_path: Dict[str, Dict[str, Any]] = {}
        by_simp: Dict[str, Dict[str, Any]] = {}

        if not arr_instances:
            return by_path, by_simp

        async with httpx.AsyncClient(timeout=15.0) as client:
            for inst in arr_instances:
                a_type = inst.get("type", "radarr").lower()
                a_name = inst.get("name") or a_type.capitalize()
                a_url = inst.get("url", "").rstrip("/")
                a_key = inst.get("api_key", "").strip()
                if not a_key or not a_url:
                    continue

                if a_type in ("radarr", "whisparr"):
                    try:
                        r = await client.get(f"{a_url}/api/v3/movie", headers={"X-Api-Key": a_key})
                        if r.status_code == 200:
                            movies = r.json()
                            for m in movies:
                                m_path = (m.get("path") or "").rstrip("/")
                                m_title = m.get("title", "")
                                m_year = m.get("year")
                                raw_imdb = m.get("imdbId") or ""
                                imdb_id = raw_imdb.strip() if raw_imdb else ""
                                tmdb_id = m.get("tmdbId") or ""
                                media_info = {
                                    "media_type": a_type,
                                    "media_instance": a_name,
                                    "id": m["id"],
                                    "title": m_title,
                                    "year": m_year,
                                    "path": m_path,
                                    "imdb_id": imdb_id,
                                    "tvdb_id": "",
                                    "tmdb_id": tmdb_id,
                                }
                                if m_path:
                                    by_path[m_path] = media_info
                                if m_title:
                                    by_simp[simplify_name(m_title)] = media_info
                                    if m_year:
                                        by_simp[simplify_name(f"{m_title} {m_year}")] = media_info
                    except Exception as e:
                        logger.debug(f"Scanner: impossible de joindre {a_name} ({e})")

                elif a_type == "sonarr":
                    try:
                        r = await client.get(f"{a_url}/api/v3/series", headers={"X-Api-Key": a_key})
                        if r.status_code == 200:
                            series = r.json()
                            for s in series:
                                s_path = (s.get("path") or "").rstrip("/")
                                s_title = s.get("title", "")
                                s_year = s.get("year")
                                raw_imdb = s.get("imdbId") or ""
                                imdb_id = raw_imdb.strip() if raw_imdb else ""
                                tvdb_id = s.get("tvdbId") or ""
                                media_info = {
                                    "media_type": "sonarr",
                                    "media_instance": a_name,
                                    "id": s["id"],
                                    "title": s_title,
                                    "year": s_year,
                                    "path": s_path,
                                    "imdb_id": imdb_id,
                                    "tvdb_id": tvdb_id,
                                    "tmdb_id": "",
                                }
                                if s_path:
                                    by_path[s_path] = media_info
                                if s_title:
                                    by_simp[simplify_name(s_title)] = media_info
                                    if s_year:
                                        by_simp[simplify_name(f"{s_title} {s_year}")] = media_info
                    except Exception as e:
                        logger.debug(f"Scanner: impossible de joindre {a_name} ({e})")

        return by_path, by_simp

    def _match_single_item(
        self,
        path_or_paths: Any,
        names_to_check: List[str],
        arr_by_path: Dict[str, Dict[str, Any]],
        arr_by_simp: Dict[str, Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        # 1. Correspondance par arborescence de dossiers
        paths = [path_or_paths] if isinstance(path_or_paths, (str, Path)) else (path_or_paths or [])
        for p in paths:
            p_str = str(p)
            for m_path, m_data in arr_by_path.items():
                if p_str.startswith(m_path + "/") or p_str == m_path:
                    return m_data

        # 2. Correspondance par nom simplifié
        for n in names_to_check:
            if not n:
                continue
            sn = simplify_name(n)
            if sn in arr_by_simp:
                return arr_by_simp[sn]

        return None

    async def _match_arr_media(
        self,
        dead_symlinks: List[Dict[str, Any]],
        arr_by_path: Optional[Dict[str, Dict[str, Any]]] = None,
        arr_by_simp: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> None:
        if arr_by_path is None or arr_by_simp is None:
            arr_by_path, arr_by_simp = await self._fetch_arr_media_index()

        for item in dead_symlinks:
            p = item["path"]
            matched = self._match_single_item(
                p,
                [item.get("filename", ""), Path(p).name, Path(p).parent.name],
                arr_by_path,
                arr_by_simp,
            )
            if matched:
                item["media_type"] = matched["media_type"]
                item["media_instance"] = matched["media_instance"]
                item["media_id"] = matched["id"]
                item["media_title"] = matched["title"]
                item["imdb_id"] = matched.get("imdb_id") or ""
                item["tvdb_id"] = matched.get("tvdb_id") or ""
                item["tmdb_id"] = matched.get("tmdb_id") or ""
                item["year"] = matched.get("year")
            else:
                if not item.get("imdb_id"):
                    m_imdb = re.search(r"\b(tt\d{6,10})\b", f"{item.get('filename', '')} {p}", re.IGNORECASE)
                    if m_imdb:
                        item["imdb_id"] = m_imdb.group(1).lower()

    async def start_scan(self, force: bool = False, force_full: bool = False) -> Dict[str, Any]:
        now = time.time()

        # 1. Si un scan est déjà en cours, on regroupe (coalescing)
        if self.status == "scanning":
            self._pending_scan = True
            logger.info("Scanner: scan déjà en cours, prochaine demande mise en file d'attente (coalescing).")
            return {"status": "scanning", "queued": True}

        # 2. Sécurité anti-flood / Cooldown pour les appels automatiques (webhooks multiples)
        elapsed = now - self._last_scan_end
        if not force and self._last_scan_end > 0 and elapsed < self._min_cooldown:
            remaining = int(self._min_cooldown - elapsed)
            logger.info(f"Scanner: cooldown actif ({remaining}s restantes). Demande différée.")
            self._pending_scan = True
            if not self._debounce_task or self._debounce_task.done():
                async def _delayed():
                    await asyncio.sleep(remaining + 2)
                    if self._pending_scan and self.status != "scanning":
                        self._pending_scan = False
                        await self.start_scan(force=True)
                self._debounce_task = asyncio.create_task(_delayed())
            return {"status": "delayed", "cooldown_remaining": remaining}

        # Annuler toute tâche différée car on démarre maintenant
        if self._debounce_task and not self._debounce_task.done():
            self._debounce_task.cancel()
            self._debounce_task = None
        self._pending_scan = False
        self._stop_requested = False

        self.status = "scanning"
        self.error_msg = ""
        self.progress = {
            "stage": "Démarrage de l'analyse (Mode incrémental rapide)..." if not force_full else "Démarrage de l'analyse (Scan complet forcé)...",
            "percent": 5,
            "files_scanned": 0,
            "dead_found": 0,
            "current_folder": "",
        }
        self._save_cache()

        async def _run():
            try:
                if self._stop_requested:
                    self._abort_scan()
                    return

                # 1. Chemins à scanner
                raw_paths = settings_db.get(
                    "media_scan_paths",
                    "/mnt/virtual/Medias/Films,/mnt/virtual/Medias/Series,/mnt/virtual/Medias/Replay,/mnt/virtual/Medias/Enfants,/mnt/virtual/Medias/Animes",
                )
                paths = [Path(p.strip()) for p in raw_paths.split(",") if p.strip()]
                scan_start_time = time.time()
                try:
                    from app.notifications import notifier
                    await notifier.notify_scan_start(is_full=force_full, paths=paths)
                except Exception as notif_err:
                    logger.warning(f"Scanner: erreur notif scan start : {notif_err}")

                # 2. Scan fichiers en thread avec cache incrémental
                cache, dead = await asyncio.to_thread(self._scan_filesystem_sync, paths, force_full)

                if self._stop_requested:
                    self._abort_scan()
                    return

                # 3. Réconciliation Radarr / Sonarr
                self.progress["stage"] = "Interrogation et réconciliation Radarr & Sonarr..."
                self.progress["percent"] = 68
                arr_by_path, arr_by_simp = await self._fetch_arr_media_index()
                await self._match_arr_media(dead, arr_by_path, arr_by_simp)

                try:
                    from app.notifications import notifier
                    notifier.reconcile_dead_links_cache(dead)
                    if dead:
                        await notifier.notify_dead_links_detected(len(dead), dead)
                except Exception as notif_err:
                    logger.warning(f"Scanner: erreur notif dead links : {notif_err}")

                if dead:
                    if settings_db.get("auto_research_dead_links", False):
                        cleaned_paths = set()
                        for item in dead:
                            if item.get("media_id"):
                                try:
                                    res = await self.trigger_research_arr(
                                        item.get("media_type", ""),
                                        int(item["media_id"]),
                                        item.get("path"),
                                        item.get("media_instance"),
                                    )
                                    if res.get("status") == "success" and item.get("path"):
                                        p_dead = Path(item["path"])
                                        if p_dead.is_symlink() and not p_dead.exists():
                                            p_dead.unlink(missing_ok=True)
                                        cleaned_paths.add(item["path"])
                                except Exception as res_err:
                                    logger.warning(f"Scanner: erreur auto_research pour {item.get('filename')}: {res_err}")
                        if cleaned_paths:
                            dead = [d for d in dead if d.get("path") not in cleaned_paths]
                            try:
                                from app.notifications import notifier
                                notifier.forget_dead_links(list(cleaned_paths))
                            except Exception:
                                pass
                            logger.info(f"Scanner: {len(cleaned_paths)} recherche(s) relancée(s) automatiquement dans *arr.")

                if self._stop_requested:
                    self._abort_scan()
                    return

                # 4. Récupération des magnets AllDebrid
                api_key = settings_db.get("api_key", "").strip()
                agent = settings_db.get("agent", "OmniSym")
                grouped: Dict[str, List[Dict[str, Any]]] = {}
                total_mags = 0

                if api_key:
                    self.progress["stage"] = "Téléchargement de la liste des magnets AllDebrid..."
                    self.progress["percent"] = 78
                    async with httpx.AsyncClient(timeout=30.0) as client:
                        r = await client.get(
                            "https://api.alldebrid.com/v4.1/magnet/status",
                            params={"agent": agent, "apikey": api_key},
                        )
                        if r.status_code == 200:
                            data = r.json()
                            if data.get("status") == "success":
                                raw_mags = data.get("data", {}).get("magnets", [])
                                self.progress["stage"] = "Filtrage et analyse des magnets de la médiathèque..."
                                self.progress["percent"] = 88

                                # Synchroniser l'historique des catégories depuis torrents_db
                                for thash, titem in torrents_db.items():
                                    tcat = titem.get("category", "")
                                    if tcat:
                                        self.torrent_categories[thash.lower()] = tcat
                                        if titem.get("ad_id"):
                                            self.torrent_categories[str(titem["ad_id"])] = tcat

                                # Pré-calcul des répertoires hors médiathèque pour exclusion instantanée
                                non_media_simps: Set[str] = set()
                                try:
                                    services_cfg = get_services_config()
                                    for s_name in services_cfg.keys():
                                        if not is_category_in_scan_paths(s_name, paths):
                                            _, t_dir = resolve_service(s_name)
                                            if t_dir.is_dir():
                                                for root, _, files in os.walk(t_dir):
                                                    for f in files:
                                                        non_media_simps.add(simplify_name(f))
                                except Exception as err_nm:
                                    logger.debug(f"Scanner: erreur indexation non_media_simps : {err_nm}")

                                for mag in raw_mags:
                                    if self._stop_requested:
                                        self._abort_scan()
                                        return

                                    status_code = int(mag.get("statusCode") or 0)
                                    orig_name = mag.get("filename") or mag.get("name") or "Nom indisponible"
                                    mag_hash = (mag.get("hash") or "").lower()
                                    mag_id = mag.get("id")
                                    mag_id_str = str(mag_id) if mag_id else ""
                                    simp = simplify_name(orig_name)

                                    # RÈGLE 1 : Ne pas afficher tant que ce n'est pas téléchargé !
                                    # statusCode < 4 (0=en attente/traitement, 1=téléchargement, 2=compression, 3=téléversement)
                                    if status_code < 4:
                                        continue

                                    # Si le torrent est actuellement en cours de téléchargement local dans torrents_db
                                    tor_entry = torrents_db.get(mag_hash)
                                    if not tor_entry and mag_id:
                                        for t_val in torrents_db.values():
                                            if t_val.get("ad_id") == mag_id:
                                                tor_entry = t_val
                                                break
                                    if tor_entry and tor_entry.get("state") in ("downloading", "queued", "copying", "checkingDL"):
                                        continue

                                    # Présent en local dans media_scan_paths ?
                                    is_local = bool(cache.get(simp))

                                    # RÈGLE 2 : Ne pas afficher si ce n'est pas dans la liste des dossiers à scanner
                                    cat = (
                                        tor_entry.get("category")
                                        if tor_entry
                                        else self.torrent_categories.get(mag_hash) or self.torrent_categories.get(mag_id_str) or ""
                                    ).lower()

                                    if not is_local:
                                        # Si le torrent provient d'un service/catégorie hors médiathèque (ex: whisparr, torrent-direct)
                                        if cat and not is_category_in_scan_paths(cat, paths):
                                            continue

                                        # Si le fichier existe dans un dossier de téléchargement hors médiathèque
                                        if simp in non_media_simps:
                                            continue

                                        # Si le magnet est mort côté API (statusCode > 4) et qu'il n'est pas lié à la médiathèque
                                        if status_code > 4:
                                            is_arr_cat = cat in ("radarr", "sonarr", "tv-sonarr")
                                            if not is_arr_cat:
                                                continue

                                    norm_name = normalize_filename(orig_name) or orig_name

                                    # Correspondance *arr pour la médiathèque
                                    local_paths = cache.get(simp) or []
                                    mag_match = self._match_single_item(
                                        local_paths,
                                        [norm_name, orig_name],
                                        arr_by_path,
                                        arr_by_simp,
                                    )

                                    mag_imdb = ""
                                    mag_tvdb = ""
                                    mag_tmdb = ""
                                    m_type = ""
                                    m_title = ""

                                    if mag_match:
                                        mag_imdb = mag_match.get("imdb_id") or ""
                                        mag_tvdb = mag_match.get("tvdb_id") or ""
                                        mag_tmdb = mag_match.get("tmdb_id") or ""
                                        m_type = mag_match.get("media_type") or ""
                                        m_title = mag_match.get("title") or ""

                                    if not mag_imdb:
                                        m_imdb = re.search(r"\b(tt\d{6,10})\b", orig_name, re.IGNORECASE)
                                        if m_imdb:
                                            mag_imdb = m_imdb.group(1).lower()

                                    mag_entry = {
                                        "id": mag_id,
                                        "name": orig_name,
                                        "hash": mag_hash,
                                        "size": mag.get("size", 0),
                                        "statusCode": status_code,
                                        "status": mag.get("status", ""),
                                        "is_local": is_local,
                                        "is_dead": status_code > 4,
                                        "downloaded": mag.get("downloaded", 0),
                                        "seeders": mag.get("seeders", 0),
                                        "imdb_id": mag_imdb,
                                        "tvdb_id": mag_tvdb,
                                        "tmdb_id": mag_tmdb,
                                        "media_type": m_type,
                                        "media_title": m_title,
                                    }

                                    if norm_name not in grouped:
                                        grouped[norm_name] = []
                                    grouped[norm_name].append(mag_entry)
                                    total_mags += 1

                                # Harmoniser les identifiants IMDb / TVDb et trier chaque groupe
                                for norm_name in grouped:
                                    mags = grouped[norm_name]
                                    g_imdb = next((m.get("imdb_id") for m in mags if m.get("imdb_id")), "")
                                    g_tvdb = next((m.get("tvdb_id") for m in mags if m.get("tvdb_id")), "")
                                    g_tmdb = next((m.get("tmdb_id") for m in mags if m.get("tmdb_id")), "")
                                    g_type = next((m.get("media_type") for m in mags if m.get("media_type")), "")
                                    g_title = next((m.get("media_title") for m in mags if m.get("media_title")), "")
                                    if g_imdb or g_tvdb or g_title:
                                        for m in mags:
                                            if not m.get("imdb_id") and g_imdb:
                                                m["imdb_id"] = g_imdb
                                            if not m.get("tvdb_id") and g_tvdb:
                                                m["tvdb_id"] = g_tvdb
                                            if not m.get("tmdb_id") and g_tmdb:
                                                m["tmdb_id"] = g_tmdb
                                            if not m.get("media_type") and g_type:
                                                m["media_type"] = g_type
                                            if not m.get("media_title") and g_title:
                                                m["media_title"] = g_title

                                    mags.sort(
                                        key=lambda x: (
                                            1 if x["is_local"] else 0,
                                            1 if x["statusCode"] == 4 else 0,
                                            x["size"],
                                        ),
                                        reverse=True,
                                    )

                if self._stop_requested:
                    self._abort_scan()
                    return

                # Calcul des statistiques
                self.progress["stage"] = "Finalisation et calcul des statistiques..."
                self.progress["percent"] = 95
                duplicates_count = sum(len(mags) - 1 for mags in grouped.values() if len(mags) > 1)
                unlinked_count = sum(
                    1 for mags in grouped.values() for m in mags if not m["is_local"] and not m["is_dead"] and m["statusCode"] == 4
                )
                api_dead_count = sum(1 for mags in grouped.values() for m in mags if m["is_dead"])

                self.local_cache = cache
                self.dead_symlinks = dead
                self.grouped_magnets = grouped
                self.total_magnets = total_mags
                self.stats = {
                    "dead_symlinks": len(dead),
                    "total_magnets": total_mags,
                    "duplicates": duplicates_count,
                    "unlinked": unlinked_count,
                    "api_dead": api_dead_count,
                    "local_links": len(cache),
                }
                self.last_update = int(time.time())
                self.status = "ready"
                self._last_scan_end = time.time()
                self.progress["stage"] = "Scan terminé avec succès"
                self.progress["percent"] = 100
                self._save_cache()
                scan_duration = time.time() - scan_start_time
                try:
                    from app.notifications import notifier
                    await notifier.notify_scan_complete(stats=self.stats, duration=scan_duration)
                except Exception as notif_err:
                    logger.warning(f"Scanner: erreur notif scan complete : {notif_err}")
                logger.info(
                    f"Scan médiathèque terminé en {scan_duration:.2f}s : {len(dead)} lien(s) mort(s), {total_mags} magnet(s), {duplicates_count} doublon(s)."
                )

                # Si de nouveaux téléchargements sont arrivés pendant l'analyse
                if self._pending_scan:
                    self._pending_scan = False
                    async def _run_pending_delayed():
                        logger.info("Scanner: exécution différée du scan pour les téléchargements reçus pendant le scan précédent (tampon 15s)...")
                        await asyncio.sleep(15)
                        await self.start_scan(force=True)
                    asyncio.create_task(_run_pending_delayed())
            except asyncio.CancelledError:
                logger.info("Scanner: tâche de scan annulée.")
                self._abort_scan()
            except Exception as e:
                logger.error(f"Erreur durant le scan scanner : {e}")
                self.status = "error"
                self.error_msg = str(e)
                self._last_scan_end = time.time()
                self.progress["stage"] = f"Erreur : {e}"
                self.progress["percent"] = 0
                self._save_cache()
                try:
                    from app.notifications import notifier
                    await notifier.notify_error("Scan de Médiathèque", str(e))
                except Exception:
                    pass

        self._current_scan_task = asyncio.create_task(_run())
        return {"status": "scanning"}

    def _abort_scan(self) -> None:
        self.status = "ready"
        self._pending_scan = False
        self._stop_requested = False
        self.progress["stage"] = "Scan interrompu par l'utilisateur."
        self.progress["percent"] = 0
        self._save_cache()
        logger.info("Scanner: scan interrompu avec succès.")

    async def stop_scan(self) -> Dict[str, Any]:
        logger.info("Scanner: demande d'interruption du scan reçue.")
        self._stop_requested = True
        self._pending_scan = False
        if self._debounce_task and not self._debounce_task.done():
            self._debounce_task.cancel()
            self._debounce_task = None
        if self._current_scan_task and not self._current_scan_task.done():
            self._current_scan_task.cancel()
        self._abort_scan()
        return {"status": "stopped", "message": "Scan interrompu"}

    async def clean_dead_symlinks(
        self,
        target_paths: Optional[List[str]] = None,
        delete_from_arr: bool = False
    ) -> Dict[str, Any]:
        paths_to_clean = target_paths if target_paths is not None else [d["path"] for d in self.dead_symlinks]
        dead_map = {d["path"]: d for d in self.dead_symlinks}
        deleted_local = 0

        # 1. Suppression des symlinks locaux
        for p_str in paths_to_clean:
            try:
                p = Path(p_str)
                if p.is_symlink() and not p.exists():
                    p.unlink(missing_ok=True)
                    deleted_local += 1
            except OSError:
                pass

        # 2. Suppression dans les instances *Arr si demandée
        arr_deleted = 0
        if delete_from_arr:
            matched_items = [dead_map[p_str] for p_str in paths_to_clean if p_str in dead_map]
            arr_deleted = await self.delete_dead_items_from_arr(matched_items)

        # 3. Suppression sur AllDebrid si le magnet existe encore sur AllDebrid
        ad_deleted = 0
        api_key = settings_db.get("api_key", "").strip()
        agent = settings_db.get("agent", "OmniSym")
        rclone_mount = Path(settings_db.get("rclone_mount_dir", "/mnt/alldebrid/magnets"))
        rclone_parts = rclone_mount.parts

        mags_to_delete_on_ad: Set[str] = set()
        for p_str in paths_to_clean:
            item = dead_map.get(p_str)
            if not item:
                continue
            target = item.get("target", "")
            if not target:
                continue
            t_parts = Path(target).parts
            if len(t_parts) > len(rclone_parts) and t_parts[:len(rclone_parts)] == rclone_parts:
                mag_folder_name = t_parts[len(rclone_parts)]
                simp_folder = simplify_name(mag_folder_name)
                for norm_name, mags in self.grouped_magnets.items():
                    for mag in mags:
                        if mag.get("name") == mag_folder_name or simplify_name(mag.get("name", "")) == simp_folder:
                            mags_to_delete_on_ad.add(str(mag.get("id")))

        if mags_to_delete_on_ad and api_key:
            async with httpx.AsyncClient(timeout=15.0) as client:
                for mag_id in mags_to_delete_on_ad:
                    try:
                        r = await client.get(
                            "https://api.alldebrid.com/v4.1/magnet/delete",
                            params={"agent": agent, "apikey": api_key, "id": mag_id},
                        )
                        if r.status_code == 200:
                            data = r.json()
                            if data.get("status") == "success" or data.get("error", {}).get("code") == "MAGNET_INVALID_ID":
                                ad_deleted += 1
                                logger.info(f"Scanner: magnet orphelin {mag_id} purgé sur AllDebrid.")
                    except Exception as e:
                        logger.warning(f"Scanner: erreur suppression AllDebrid magnet {mag_id} : {e}")

        # 4. Mettre à jour la liste des liens morts
        cleaned_set = set(paths_to_clean)
        self.dead_symlinks = [d for d in self.dead_symlinks if d["path"] not in cleaned_set]
        self.stats["dead_symlinks"] = len(self.dead_symlinks)
        self._save_cache()
        try:
            from app.notifications import notifier
            notifier.forget_dead_links(paths_to_clean)
        except Exception:
            pass
        if deleted_local > 0:
            try:
                from app.notifications import notifier
                await notifier.notify_dead_links_cleaned(deleted_local, deleted_arr=arr_deleted > 0)
            except Exception as notif_err:
                logger.warning(f"Scanner: erreur notif clean dead : {notif_err}")
        return {"deleted": deleted_local, "deleted_arr": arr_deleted, "deleted_ad": ad_deleted}

    async def delete_dead_items_from_arr(self, items: List[Dict[str, Any]]) -> int:
        """Supprime une liste de médias associés dans leurs instances Radarr / Sonarr / Whisparr."""
        arr_deleted = 0
        if not items:
            return 0
        arr_instances = get_arr_instances()
        inst_map = {inst.get("name", "").strip().lower(): inst for inst in arr_instances}
        type_map = {inst.get("type", "").strip().lower(): inst for inst in arr_instances}

        async with httpx.AsyncClient(timeout=15.0) as client:
            for item in items:
                p_str = str(item.get("path") or "")
                m_type = item.get("media_type")
                m_inst = item.get("media_instance", "")
                m_id = item.get("media_id")
                if not m_id:
                    continue

                target_inst = inst_map.get(m_inst.lower()) or type_map.get(str(m_type).lower())
                if not target_inst:
                    continue
                target_url = target_inst.get("url", "").rstrip("/")
                target_key = target_inst.get("api_key", "").strip()
                target_type = target_inst.get("type", m_type).lower()
                if not target_key or not target_url:
                    continue

                if target_type in ("radarr", "whisparr"):
                    try:
                        r = await client.delete(
                            f"{target_url}/api/v3/movie/{m_id}",
                            headers={"X-Api-Key": target_key},
                            params={"deleteFiles": "false", "addImportExclusion": "false"},
                        )
                        if r.status_code in (200, 204):
                            arr_deleted += 1
                            logger.info(f"Scanner: film supprimé de {target_inst.get('name')} (ID: {m_id}, Titre: {item.get('media_title')})")
                        else:
                            logger.warning(f"Scanner: suppression {target_inst.get('name')} movie {m_id} statut: {r.status_code}")
                    except Exception as e:
                        logger.error(f"Scanner: erreur suppression {target_inst.get('name')} : {e}")

                elif target_type == "sonarr":
                    try:
                        r_ep = await client.get(
                            f"{target_url}/api/v3/episodefile",
                            headers={"X-Api-Key": target_key},
                            params={"seriesId": m_id},
                        )
                        deleted_ep = False
                        if r_ep.status_code == 200:
                            ep_files = r_ep.json()
                            p_name = Path(p_str).name
                            matched_ep = next(
                                (ef for ef in ep_files if ef.get("path") == p_str or Path(ef.get("path", "")).name == p_name),
                                None,
                            )
                            if matched_ep:
                                r_del = await client.delete(
                                    f"{target_url}/api/v3/episodefile/{matched_ep['id']}",
                                    headers={"X-Api-Key": target_key},
                                )
                                if r_del.status_code in (200, 204):
                                    arr_deleted += 1
                                    deleted_ep = True
                                    logger.info(f"Scanner: fichier d'épisode {matched_ep['id']} supprimé de {target_inst.get('name')}")
                                if len(ep_files) <= 1:
                                    await client.delete(
                                        f"{target_url}/api/v3/series/{m_id}",
                                        headers={"X-Api-Key": target_key},
                                        params={"deleteFiles": "false", "addImportListExclusion": "false"},
                                    )
                                    logger.info(f"Scanner: série vide {m_id} supprimée de {target_inst.get('name')}.")
                                else:
                                    await client.post(
                                        f"{target_url}/api/v3/command",
                                        headers={"X-Api-Key": target_key},
                                        json={"name": "RescanSeries", "seriesId": int(m_id)},
                                    )

                        if not deleted_ep:
                            r_s = await client.delete(
                                f"{target_url}/api/v3/series/{m_id}",
                                headers={"X-Api-Key": target_key},
                                params={"deleteFiles": "false", "addImportListExclusion": "false"},
                            )
                            if r_s.status_code in (200, 204):
                                arr_deleted += 1
                                logger.info(f"Scanner: série {m_id} supprimée de {target_inst.get('name')} ({item.get('media_title')})")
                    except Exception as e:
                        logger.error(f"Scanner: erreur suppression {target_inst.get('name')} : {e}")
        return arr_deleted

    async def delete_magnets(
        self,
        magnet_ids_and_names: List[Dict[str, Any]],
        delete_local: bool = True
    ) -> int:
        api_key = settings_db.get("api_key", "").strip()
        agent = settings_db.get("agent", "OmniSym")
        deleted_count = 0
        deleted_ids: Set[str] = set()

        async with httpx.AsyncClient(timeout=15.0) as client:
            for item in magnet_ids_and_names:
                mag_id = item.get("id")
                if not mag_id:
                    continue
                raw_name = item.get("name", "")

                # 1. Suppression AllDebrid
                try:
                    r = await client.get(
                        "https://api.alldebrid.com/v4.1/magnet/delete",
                        params={"agent": agent, "apikey": api_key, "id": mag_id},
                    )
                    if r.status_code == 200:
                        data = r.json()
                        if data.get("status") == "success":
                            deleted_count += 1
                            deleted_ids.add(str(mag_id))
                        elif data.get("error", {}).get("code") == "MAGNET_INVALID_ID":
                            deleted_count += 1
                            deleted_ids.add(str(mag_id))
                        else:
                            logger.warning(f"AllDebrid delete magnet {mag_id} returned: {data}")
                    else:
                        logger.warning(f"AllDebrid delete magnet {mag_id} HTTP error: {r.status_code}")
                except Exception as e:
                    logger.error(f"Erreur requête AllDebrid delete magnet {mag_id} : {e}")

                # 2. Suppression locale simultanée des symlinks associés (uniquement si delete_local=True)
                if delete_local:
                    simp = simplify_name(raw_name)
                    for path_str in self.local_cache.get(simp, []):
                        try:
                            p = Path(path_str)
                            if p.is_symlink():
                                p.unlink(missing_ok=True)
                        except OSError:
                            pass

        # 3. Mettre à jour immédiatement la mémoire et le cache disque
        if deleted_ids:
            new_grouped: Dict[str, List[Dict[str, Any]]] = {}
            for norm_name, mags in self.grouped_magnets.items():
                remaining = [m for m in mags if str(m.get("id")) not in deleted_ids]
                if remaining:
                    new_grouped[norm_name] = remaining
            self.grouped_magnets = new_grouped
            self.total_magnets = sum(len(mags) for mags in self.grouped_magnets.values())
            self.stats["total_magnets"] = self.total_magnets
            self.stats["duplicates"] = sum(len(mags) - 1 for mags in self.grouped_magnets.values() if len(mags) > 1)
            self.stats["unlinked"] = sum(
                1 for mags in self.grouped_magnets.values() for m in mags if not m.get("is_local") and not m.get("is_dead") and m.get("statusCode") == 4
            )
            self.stats["api_dead"] = sum(1 for mags in self.grouped_magnets.values() for m in mags if m.get("is_dead"))
            self._save_cache()

        # 4. Lancer une réconciliation complète en tâche de fond
        await self.start_scan()
        return deleted_count

    async def trigger_research_arr(
        self,
        media_type: str,
        media_id: int,
        dead_path: Optional[str] = None,
        media_instance: Optional[str] = None,
    ) -> Dict[str, Any]:
        # Si un chemin de lien mort est spécifié, on le purge d'abord sur le disque
        if dead_path:
            try:
                p = Path(dead_path)
                if p.is_symlink() or not p.exists():
                    p.unlink(missing_ok=True)
            except OSError:
                pass
            try:
                from app.notifications import notifier
                notifier.forget_dead_links([dead_path])
            except Exception:
                pass

        arr_instances = get_arr_instances()
        target_inst = None
        if media_instance:
            target_inst = next(
                (i for i in arr_instances if (i.get("name") or "").strip().lower() == media_instance.strip().lower()),
                None,
            )
        if not target_inst and media_type:
            target_inst = next(
                (i for i in arr_instances if (i.get("type") or "").strip().lower() == media_type.strip().lower()),
                None,
            )

        if not target_inst:
            return {"status": "error", "message": f"Aucune instance *arr configurée pour {media_instance or media_type}"}

        target_url = target_inst.get("url", "").rstrip("/")
        target_key = target_inst.get("api_key", "").strip()
        target_type = target_inst.get("type", media_type).lower()
        inst_name = target_inst.get("name") or target_type.capitalize()

        if not target_url or not target_key:
            return {"status": "error", "message": f"URL ou Clé API manquante pour {inst_name}"}

        async with httpx.AsyncClient(timeout=25.0) as client:
            if target_type == "radarr":
                # 1. Vérifier le film et supprimer le MovieFile mort pour que Radarr sache qu'il n'a plus le fichier
                try:
                    r_movie = await client.get(
                        f"{target_url}/api/v3/movie/{media_id}",
                        headers={"X-Api-Key": target_key}
                    )
                    if r_movie.status_code == 200:
                        movie_data = r_movie.json()
                        file_id = movie_data.get("movieFileId") or (movie_data.get("movieFile") or {}).get("id")
                        if file_id:
                            r_del = await client.delete(
                                f"{target_url}/api/v3/moviefile/{file_id}",
                                headers={"X-Api-Key": target_key}
                            )
                            logger.info(f"Scanner: MovieFile {file_id} purgé dans {inst_name} pour relance (statut {r_del.status_code})")
                        if not movie_data.get("monitored"):
                            movie_data["monitored"] = True
                            await client.put(
                                f"{target_url}/api/v3/movie/{media_id}",
                                headers={"X-Api-Key": target_key},
                                json=movie_data
                            )
                except Exception as e:
                    logger.warning(f"Scanner: avertissement purge MovieFile {inst_name} ({media_id}): {e}")

                # 2. Rescan du film pour synchroniser Radarr
                try:
                    await client.post(
                        f"{target_url}/api/v3/command",
                        headers={"X-Api-Key": target_key},
                        json={"name": "RescanMovie", "movieId": int(media_id)},
                    )
                except Exception:
                    pass

                await asyncio.sleep(0.5)

                # 3. Déclenchement de la recherche automatique
                r = await client.post(
                    f"{target_url}/api/v3/command",
                    headers={"X-Api-Key": target_key},
                    json={"name": "MoviesSearch", "movieIds": [int(media_id)]},
                )
                if r.status_code in (200, 201):
                    return {"status": "success", "message": f"Recherche {inst_name} lancée avec succès", "data": r.json()}
                return {"status": "error", "message": f"{inst_name} a renvoyé une erreur ({r.status_code}): {r.text}"}

            elif target_type == "sonarr":
                # 1. Vérifier les épisodes et supprimer l'EpisodeFile mort
                try:
                    r_ep = await client.get(
                        f"{target_url}/api/v3/episodefile",
                        headers={"X-Api-Key": target_key},
                        params={"seriesId": int(media_id)}
                    )
                    if r_ep.status_code == 200:
                        ep_files = r_ep.json()
                        p_name = Path(dead_path).name if dead_path else ""
                        for ef in ep_files:
                            if ef.get("path") == dead_path or (p_name and Path(ef.get("path", "")).name == p_name):
                                r_del = await client.delete(
                                    f"{target_url}/api/v3/episodefile/{ef['id']}",
                                    headers={"X-Api-Key": target_key}
                                )
                                logger.info(f"Scanner: EpisodeFile {ef['id']} purgé dans {inst_name} (statut {r_del.status_code})")
                                break
                except Exception as e:
                    logger.warning(f"Scanner: avertissement purge EpisodeFile {inst_name} : {e}")

                # 2. Rescan de la série
                try:
                    await client.post(
                        f"{target_url}/api/v3/command",
                        headers={"X-Api-Key": target_key},
                        json={"name": "RescanSeries", "seriesId": int(media_id)},
                    )
                except Exception:
                    pass

                await asyncio.sleep(0.5)

                # 3. Recherche automatique de la série
                r = await client.post(
                    f"{target_url}/api/v3/command",
                    headers={"X-Api-Key": target_key},
                    json={"name": "SeriesSearch", "seriesId": int(media_id)},
                )
                if r.status_code in (200, 201):
                    return {"status": "success", "message": f"Recherche {inst_name} lancée avec succès", "data": r.json()}
                return {"status": "error", "message": f"{inst_name} a renvoyé une erreur ({r.status_code}): {r.text}"}

            elif target_type == "whisparr":
                # 1. Purge du fichier dans Whisparr
                try:
                    r_wh = await client.get(
                        f"{target_url}/api/v3/movie/{media_id}",
                        headers={"X-Api-Key": target_key}
                    )
                    if r_wh.status_code == 200:
                        wh_data = r_wh.json()
                        file_id = wh_data.get("movieFileId") or (wh_data.get("movieFile") or {}).get("id")
                        if file_id:
                            await client.delete(
                                f"{target_url}/api/v3/moviefile/{file_id}",
                                headers={"X-Api-Key": target_key}
                            )
                        if not wh_data.get("monitored"):
                            wh_data["monitored"] = True
                            await client.put(
                                f"{target_url}/api/v3/movie/{media_id}",
                                headers={"X-Api-Key": target_key},
                                json=wh_data
                            )
                except Exception as e:
                    logger.warning(f"Scanner: avertissement purge {inst_name} : {e}")

                # 2. Recherche automatique Whisparr
                r = await client.post(
                    f"{target_url}/api/v3/command",
                    headers={"X-Api-Key": target_key},
                    json={"name": "MoviesSearch", "movieIds": [int(media_id)]},
                )
                if r.status_code in (200, 201):
                    return {"status": "success", "message": f"Recherche {inst_name} lancée avec succès", "data": r.json()}
                return {"status": "error", "message": f"{inst_name} a renvoyé une erreur ({r.status_code}): {r.text}"}

        return {"status": "error", "message": f"Type de service non pris en charge : {target_type}"}


scanner_service = ScannerService()
