import asyncio
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import httpx

from app.alldebrid import (
    alldebrid_delete_magnet,
    alldebrid_expand_redirector,
    alldebrid_get_magnet_files,
    alldebrid_get_statuses,
    alldebrid_unlock_link,
    check_alldebrid_api_health,
)
from app.bencode import get_subfolder_name, is_hash_name, sanitize_filename
from app.config import logger
from app.mega import download_mega_files, parse_mega_url, resolve_mega_link
from app.state import (
    api_health,
    resolve_service,
    save_state,
    settings_db,
    state_lock,
    torrents_db,
)
from app.storage import (
    download_http_file_chunked,
    ensure_unique_target_dir,
    find_mounted_files,
    get_unique_file_path,
    is_already_imported_by_arr,
    materialize_files_for_torrent,
    plan_torrent_destinations,
    refresh_rclone_vfs,
    remove_local_artifacts,
)

RCLONE_RETRY_DELAYS = [10, 20, 30, 60, 120, 180]


def _is_redirector_or_folder_url(url: str) -> bool:
    u = (url or "").lower()
    return any(
        p in u
        for p in (
            "mega.nz/folder/",
            "mega.co.nz/folder/",
            "mega.nz/#f!",
            "mega.co.nz/#f!",
            "drive.google.com/drive/folders",
            "1fichier.com/dir/",
        )
    )


class TransferAbortedError(Exception):
    """Levée lorsque le transfert en cours est annulé suite à une modification ou réinitialisation."""


def _update_global_download_stat(size_bytes: int, duration_sec: float) -> None:
    if size_bytes <= 0 or duration_sec <= 0:
        return
    g_stat = settings_db.get("global_download_stat")
    if not isinstance(g_stat, dict):
        g_stat = {"count": 0, "total_bytes": 0, "total_duration": 0.0, "avg_speed": 0}
    g_count = int(g_stat.get("count") or 0) + 1
    g_bytes = int(g_stat.get("total_bytes") or 0) + int(size_bytes)
    g_dur = float(g_stat.get("total_duration") or 0.0) + float(duration_sec)
    g_avg = int(g_bytes / g_dur) if g_dur > 0 else 0
    settings_db["global_download_stat"] = {
        "count": g_count,
        "total_bytes": g_bytes,
        "total_duration": round(g_dur, 2),
        "avg_speed": g_avg,
    }


_worker_wake_event: Optional[asyncio.Event] = None


def wake_worker() -> None:
    if _worker_wake_event is not None:
        _worker_wake_event.set()


async def _sleep_or_wake(timeout: float) -> bool:
    global _worker_wake_event
    if _worker_wake_event is None:
        _worker_wake_event = asyncio.Event()
    if _worker_wake_event.is_set():
        _worker_wake_event.clear()
        return True
    try:
        await asyncio.wait_for(_worker_wake_event.wait(), timeout=max(0.1, float(timeout)))
        _worker_wake_event.clear()
        return True
    except asyncio.TimeoutError:
        return False


async def background_worker() -> None:
    logger.info("Worker OmniSym actif et en écoute.")
    copying_hashes: Set[str] = set()
    active_downloads: Set[str] = set()
    active_folder_items: Set[str] = set()
    active_folder_files: Set[str] = set()
    active_target_paths: Set[str] = set()

    def _total_active_slots() -> int:
        # Compte les téléchargements unitaires + chaque fichier actif dans les dossiers
        return len(active_downloads - active_folder_items) + max(len(active_folder_items), len(active_folder_files))

    def _mark_queued_locked(h: str) -> bool:
        it = torrents_db.get(h)
        if not it:
            return False
        changed = False
        if it.get("state") != "queued":
            it["state"] = "queued"
            changed = True
        if int(it.get("dlspeed") or 0) != 0:
            it["dlspeed"] = 0
            changed = True
        return changed

    async def _run_transfer(
        http_client: httpx.AsyncClient,
        info_hash: str,
        item_snapshot: Dict[str, Any],
        mounted_files: List[Path],
        mode: str,
        dest_dir: Path,
        target_path: Optional[str] = None,
    ) -> None:
        tg_tracker = None
        expected_nonce = int(item_snapshot.get("restart_nonce") or 0)
        try:
            if mode == "download" and settings_db.get("telegram_enabled") and settings_db.get("telegram_notify_progress", True):
                try:
                    from app.notifications import TelegramProgressTracker
                    total_exp = int(item_snapshot.get("size") or 0)
                    tg_tracker = TelegramProgressTracker(
                        name=item_snapshot["name"],
                        category=item_snapshot.get("category", ""),
                        mode=mode,
                        total_expected=total_exp,
                        loop=asyncio.get_running_loop(),
                    )
                    await tg_tracker.init_message()
                except Exception as tg_err:
                    logger.debug(f"Worker: init TelegramProgressTracker err: {tg_err}")

            def on_progress(bytes_copied: int, total_expected: int, instant_speed: float):
                cur = torrents_db.get(info_hash)
                if not cur or int(cur.get("restart_nonce") or 0) != expected_nonce or cur.get("state") == "pausedDL":
                    raise TransferAbortedError("Transfert annulé ou mis en pause")
                cur["dlspeed"] = int(instant_speed)
                if total_expected > 0:
                    cur["progress"] = min(0.99, round(bytes_copied / total_expected, 4))
                    rem = max(0, total_expected - bytes_copied)
                    cur["eta"] = int(rem / instant_speed) if instant_speed > 0 else 0
                if tg_tracker:
                    tg_tracker.update_progress(bytes_copied, total_expected, instant_speed)

            speed_limit_mb = float(settings_db.get("download_speed_limit", 0))
            speed_limit_bytes = int(speed_limit_mb * 1024 * 1024)

            content_path, linked_paths, total_copied, duration = await asyncio.to_thread(
                materialize_files_for_torrent,
                item_snapshot,
                mounted_files,
                mode,
                dest_dir,
                speed_limit_bytes,
                on_progress if mode == "download" else None,
            )
            now_done = int(time.time())
            ad_id = int(item_snapshot.get("ad_id") or 0)
            deleted_on_ad = False

            avg_speed = int(total_copied / duration) if duration > 0 and total_copied > 0 else 0
            save_path_final = str(dest_dir)
            if item_snapshot.get("subfolder_mode") in ("auto", "manual") and content_path:
                c_p = Path(content_path)
                save_path_final = str(c_p.parent if c_p.is_file() else c_p)

            stale_abort = False
            async with state_lock:
                cur_item = torrents_db.get(info_hash)
                if not cur_item or int(cur_item.get("restart_nonce") or 0) != expected_nonce:
                    stale_abort = True
                else:
                    if mode == "download":
                        settings_db["last_download_stat"] = {
                            "name": item_snapshot["name"],
                            "size": total_copied,
                            "duration": round(duration, 1),
                            "avg_speed": avg_speed,
                            "timestamp": now_done,
                        }
                        _update_global_download_stat(total_copied, duration)
                    if mode == "download" and settings_db.get("delete_on_dl_complete") and ad_id and settings_db.get("api_key"):
                        await alldebrid_delete_magnet(http_client, ad_id)
                        deleted_on_ad = True
                    if isinstance(cur_item.get("folder_files"), list):
                        ff_status = "skipped" if cur_item.get("conflict_action") == "skip" and not linked_paths else "done"
                        for ff_it in cur_item["folder_files"]:
                            if isinstance(ff_it, dict) and ff_it.get("status") != "excluded":
                                ff_it["status"] = ff_status
                                ff_it["progress"] = 1.0
                    cur_item.pop("conflict_action", None)
                    cur_item.pop("conflict_info", None)
                    cur_item.pop("force_start", None)
                    cur_item.update(
                        {
                            "name": item_snapshot["name"],
                            "size": item_snapshot["size"],
                            "progress": 1.0,
                            "dlspeed": 0,
                            "avg_speed": avg_speed,
                            "state": "pausedUP",
                            "transfer_mode": mode,
                            "save_path": save_path_final,
                            "content_path": content_path,
                            "linked_paths": linked_paths,
                            "completion_on": now_done,
                            "files_linked": len(mounted_files),
                            "deleted_on_ad": deleted_on_ad,
                            "error_msg": "",
                        }
                    )
                    save_state()
            if stale_abort:
                remove_local_artifacts({
                    "hash": info_hash,
                    "save_path": save_path_final,
                    "content_path": content_path,
                    "linked_paths": linked_paths,
                })
                logger.info(f"Transfert obsolète ignoré pour {item_snapshot.get('name')} ({info_hash[:8]}).")
                return
            if mode == "download":
                speed_str = f"{avg_speed / (1024*1024):.2f} Mo/s" if avg_speed >= 1024*1024 else f"{avg_speed / 1024:.1f} Ko/s"
                logger.info(f"Fichier(s) téléchargé(s) ({len(mounted_files)} fichier(s)) -> {content_path} (Vitesse moy : {speed_str} en {duration:.1f}s)")
            else:
                logger.info(f"Symlink(s) créé(s) ({len(mounted_files)} fichier(s)) -> {content_path}")
            try:
                if tg_tracker:
                    await tg_tracker.complete(
                        total_copied=total_copied if mode == "download" else item_snapshot.get("size", 0),
                        duration=round(duration, 1),
                        avg_speed=avg_speed,
                    )
                else:
                    from app.notifications import notifier
                    await notifier.notify_download_complete(
                        name=item_snapshot["name"],
                        category=item_snapshot.get("category", ""),
                        mode=mode,
                        size_bytes=total_copied if mode == "download" else item_snapshot.get("size", 0),
                        duration=round(duration, 1),
                        avg_speed=avg_speed,
                    )
            except Exception as notif_err:
                logger.warning(f"Worker: erreur notif download complete : {notif_err}")
        except TransferAbortedError:
            logger.info(f"Transfert ({mode}) interrompu pour {item_snapshot.get('name')} ({info_hash[:8]}).")
            async with state_lock:
                if info_hash in torrents_db:
                    torrents_db[info_hash]["dlspeed"] = 0
                    torrents_db[info_hash].pop("force_start", None)
                    save_state()
            remove_local_artifacts({
                "hash": info_hash,
                "save_path": str(dest_dir),
                "content_path": "",
                "linked_paths": [],
            })
        except Exception as exc:
            logger.error(f"Erreur transfert ({mode}) pour {item_snapshot.get('name')} : {exc}")
            if tg_tracker:
                try:
                    await tg_tracker.fail(str(exc))
                except Exception:
                    pass
            async with state_lock:
                if info_hash in torrents_db:
                    torrents_db[info_hash]["state"] = "error"
                    torrents_db[info_hash]["dlspeed"] = 0
                    torrents_db[info_hash]["error_msg"] = f"Erreur copie/symlink : {exc}"
                    torrents_db[info_hash].pop("force_start", None)
                    save_state()
            try:
                from app.notifications import notifier
                await notifier.notify_error(
                    title=f"Erreur transfert ({mode}) : {item_snapshot.get('name')}",
                    message=str(exc),
                )
            except Exception:
                pass
        finally:
            copying_hashes.discard(info_hash)
            active_downloads.discard(info_hash)
            if target_path:
                active_target_paths.discard(target_path)

    async def _run_ddl_download(
        http_client: httpx.AsyncClient,
        item_id: str,
        item_snapshot: Dict[str, Any],
        dest_dir: Path,
    ) -> None:
        expected_nonce = int(item_snapshot.get("restart_nonce") or 0)
        tmp_file: Optional[Path] = None
        try:
            raw_name = item_snapshot.get("name") or "fichier"
            clean_name = sanitize_filename(raw_name) or "fichier"

            subfolder_mode = (item_snapshot.get("subfolder_mode") or "none").strip().lower()
            custom_subfolder = (item_snapshot.get("custom_subfolder") or "").strip()

            if item_snapshot.get("subfolder_resolved"):
                target_dir = dest_dir
            elif subfolder_mode == "auto":
                sub_name = get_subfolder_name(clean_name)
                target_dir = dest_dir if dest_dir.name == sub_name else (dest_dir / sub_name)
            elif subfolder_mode == "manual":
                clean_sub = sanitize_filename(custom_subfolder) or get_subfolder_name(clean_name)
                target_dir = dest_dir if dest_dir.name == clean_sub else (dest_dir / clean_sub)
            else:
                target_dir = dest_dir

            target_dir.mkdir(parents=True, exist_ok=True)
            is_mega = bool(item_snapshot.get("is_mega") and item_snapshot.get("mega_info"))
            is_ad_folder = bool(item_snapshot.get("is_ad_folder") and item_snapshot.get("ad_redirect_links"))
            target_file = target_dir / clean_name
            tmp_file = target_dir / f".{clean_name}.{item_id[:8]}.part"
            download_url = item_snapshot.get("download_url")

            if not is_mega and not is_ad_folder and not download_url:
                raise RuntimeError("URL de téléchargement direct absente")

            total_expected = int(item_snapshot.get("size") or 0)
            speed_limit_mb = float(settings_db.get("download_speed_limit", 0))
            speed_limit_bytes = int(speed_limit_mb * 1024 * 1024)

            tg_tracker = None
            if settings_db.get("telegram_enabled") and settings_db.get("telegram_notify_progress", True):
                try:
                    from app.notifications import TelegramProgressTracker
                    tg_tracker = TelegramProgressTracker(
                        name=clean_name,
                        category=item_snapshot.get("category", ""),
                        mode="download",
                        total_expected=total_expected,
                        loop=asyncio.get_running_loop(),
                    )
                    await tg_tracker.init_message()
                except Exception as tg_err:
                    logger.debug(f"Worker: init TelegramProgressTracker DDL err: {tg_err}")

            async with state_lock:
                if item_id in torrents_db:
                    torrents_db[item_id]["state"] = "copying"
                    torrents_db[item_id]["save_path"] = str(target_dir)
                    save_state()

            logger.info(f"Début téléchargement DDL -> {target_file} (Taille : {total_expected} octets)")

            def on_progress(bytes_copied: int, total_exp: int, instant_speed: float):
                cur = torrents_db.get(item_id)
                if not cur or int(cur.get("restart_nonce") or 0) != expected_nonce or cur.get("state") == "pausedDL":
                    raise TransferAbortedError("Téléchargement DDL annulé ou mis en pause")
                cur["dlspeed"] = int(instant_speed)
                if total_exp > 0:
                    cur["progress"] = min(0.99, round(bytes_copied / total_exp, 4))
                    rem = max(0, total_exp - bytes_copied)
                    cur["eta"] = int(rem / instant_speed) if instant_speed > 0 else 0
                if tg_tracker:
                    tg_tracker.update_progress(bytes_copied, total_exp, instant_speed)

            if is_ad_folder:
                ad_links: List[str] = list(item_snapshot.get("ad_redirect_links") or [])
                total_files = len(ad_links)
                if item_snapshot.get("target_folder"):
                    folder_root = Path(str(item_snapshot["target_folder"]))
                elif target_dir.name == clean_name:
                    folder_root = target_dir
                else:
                    async with state_lock:
                        folder_root = ensure_unique_target_dir(target_dir / clean_name, exclude_hash=item_id)
                        if item_id in torrents_db:
                            torrents_db[item_id]["target_folder"] = str(folder_root)
                            save_state()
                folder_root.mkdir(parents=True, exist_ok=True)
                t_ad_start = time.time()
                total_copied = 0
                final_linked_paths: List[str] = []
                ddl_pwd = item_snapshot.get("password") or None
                consecutive_errors = 0
                skipped_count = 0

                cur_entry = torrents_db.get(item_id)
                if cur_entry is not None and not isinstance(cur_entry.get("folder_files"), list):
                    cur_entry["folder_files"] = [
                        {"name": f"Fichier #{i + 1}", "size": 0, "status": "pending"} for i in range(total_files)
                    ]

                def _set_folder_file_meta(
                    file_idx: int,
                    status: str,
                    fname_val: Optional[str] = None,
                    sz_val: Optional[int] = None,
                    err_val: str = "",
                    rel_path_val: Optional[str] = None,
                ) -> None:
                    ce = torrents_db.get(item_id)
                    if not ce:
                        return
                    ff = ce.get("folder_files")
                    if isinstance(ff, list) and 0 <= file_idx < len(ff):
                        ff[file_idx]["status"] = status
                        if fname_val:
                            ff[file_idx]["name"] = fname_val
                        if sz_val is not None and sz_val > 0:
                            ff[file_idx]["size"] = int(sz_val)
                        if rel_path_val:
                            ff[file_idx]["rel_path"] = rel_path_val
                        if err_val:
                            ff[file_idx]["error"] = err_val
                        elif "error" in ff[file_idx]:
                            ff[file_idx].pop("error", None)

                folder_concurrency = max(1, min(10, int(settings_db.get("folder_concurrent_files", 3))))
                idx_queue: asyncio.Queue[int] = asyncio.Queue()

                done_or_skipped = 0
                cur_ff_init = cur_entry.get("folder_files") if cur_entry else None
                for i in range(total_files):
                    if isinstance(cur_ff_init, list) and i < len(cur_ff_init):
                        meta_i = cur_ff_init[i]
                        st_i = meta_i.get("status")
                        if st_i == "excluded":
                            done_or_skipped += 1
                            continue
                        if st_i == "done":
                            rel_p_i = meta_i.get("rel_path")
                            exp_sz_i = int(meta_i.get("size") or 0)
                            if rel_p_i:
                                cand_i = folder_root / rel_p_i
                                if cand_i.exists() and not cand_i.is_symlink():
                                    sz_i = cand_i.stat().st_size
                                    if exp_sz_i <= 0 or sz_i == exp_sz_i:
                                        total_copied += sz_i
                                        final_linked_paths.append(str(cand_i))
                                        done_or_skipped += 1
                                        continue
                            else:
                                fname_i = str(meta_i.get("name") or "")
                                if fname_i and not fname_i.startswith("Fichier #"):
                                    cand_i = folder_root / fname_i
                                    sz_i = cand_i.stat().st_size if (cand_i.exists() and not cand_i.is_symlink()) else exp_sz_i
                                    total_copied += sz_i
                                    final_linked_paths.append(str(cand_i) if cand_i.exists() else str(folder_root))
                                    done_or_skipped += 1
                                    continue
                    idx_queue.put_nowait(i)

                active_speeds: Dict[int, float] = {}
                active_fracs: Dict[int, float] = {}
                recent_bytes: List[Tuple[float, int]] = []
                abort_exc: Optional[Exception] = None
                last_file_err: Optional[Exception] = None
                files_since_save = 0

                def _refresh_folder_progress(label_txt: str = "") -> None:
                    cur = torrents_db.get(item_id)
                    if not cur:
                        return
                    now_r = time.time()
                    cutoff = now_r - 4.0
                    while recent_bytes and recent_bytes[0][0] < cutoff:
                        recent_bytes.pop(0)
                    live_sum = sum(active_speeds.values())
                    window_span = min(4.0, max(0.5, now_r - t_ad_start))
                    rolling_rate = (sum(b for _, b in recent_bytes) / window_span) if recent_bytes else 0.0
                    cur["dlspeed"] = int(max(live_sum, rolling_rate))
                    total_frac = done_or_skipped + sum(active_fracs.values())
                    cur["progress"] = min(0.99, round(total_frac / total_files, 4)) if total_files > 0 else 0.0
                    if label_txt:
                        cur["retry_status"] = label_txt
                    if tg_tracker:
                        tg_total = total_expected if total_expected > 0 else (
                            int(total_copied / cur["progress"]) if cur["progress"] > 0.01 and total_copied > 0 else max(1, total_files)
                        )
                        tg_done = int(cur["progress"] * tg_total) if (total_expected > 0 or total_copied > 0) else done_or_skipped
                        tg_tracker.update_progress(tg_done, tg_total, float(cur["dlspeed"]), waiting_slot=(cur.get("state") == "queued"))

                _refresh_folder_progress(f"{done_or_skipped}/{total_files} ({folder_concurrency} //)")

                async def _folder_worker() -> None:
                    nonlocal total_copied, consecutive_errors, skipped_count, done_or_skipped, abort_exc, last_file_err, files_since_save
                    while abort_exc is None:
                        try:
                            idx = idx_queue.get_nowait()
                        except asyncio.QueueEmpty:
                            break
                        rlink = ad_links[idx]
                        try:
                            cur_check = torrents_db.get(item_id)
                            if not cur_check or int(cur_check.get("restart_nonce") or 0) != expected_nonce or cur_check.get("state") == "pausedDL":
                                abort_exc = TransferAbortedError("Téléchargement DDL annulé ou mis en pause")
                                break
                            cur_ff = cur_check.get("folder_files")
                            if isinstance(cur_ff, list) and idx < len(cur_ff) and cur_ff[idx].get("status") == "excluded":
                                done_or_skipped += 1
                                continue

                            slot_key = f"{item_id}:{idx}"
                            while abort_exc is None:
                                cur_c = torrents_db.get(item_id)
                                if not cur_c or int(cur_c.get("restart_nonce") or 0) != expected_nonce or cur_c.get("state") == "pausedDL":
                                    abort_exc = TransferAbortedError("Téléchargement DDL annulé ou mis en pause")
                                    break
                                g_max = max(1, int(settings_db.get("max_concurrent_downloads", 3)))
                                non_folder_slots = len(active_downloads - active_folder_items)
                                # Respecter la limite globale max_concurrent_downloads (liens + fichiers de dossiers)
                                if bool(cur_c.get("force_start")) or (non_folder_slots + len(active_folder_files)) < g_max:
                                    active_folder_files.add(slot_key)
                                    if cur_c.get("state") == "queued":
                                        cur_c["state"] = "copying"
                                    break
                                has_own_slot = any(k.startswith(f"{item_id}:") for k in active_folder_files)
                                if not has_own_slot and cur_c.get("state") in ("copying", "downloading"):
                                    cur_c["state"] = "queued"
                                    cur_c["dlspeed"] = 0
                                await asyncio.sleep(0.4)
                            if abort_exc is not None:
                                active_folder_files.discard(slot_key)
                                break

                            file_done = False
                            file_err: Optional[Exception] = None
                            attempt = 0
                            max_attempts = 2
                            while attempt < max_attempts:
                                cur_check = torrents_db.get(item_id)
                                if not cur_check or int(cur_check.get("restart_nonce") or 0) != expected_nonce or cur_check.get("state") == "pausedDL":
                                    abort_exc = TransferAbortedError("Téléchargement DDL annulé ou mis en pause")
                                    return
                                try:
                                    f_info = await alldebrid_unlock_link(http_client, rlink, password=ddl_pwd)
                                    fname = sanitize_filename(str(f_info.get("filename") or f"fichier_{idx + 1}")) or f"fichier_{idx + 1}"
                                    rel_sub = str(f_info.get("path") or "").strip().strip("/")
                                    sub_parts = [sanitize_filename(p) for p in rel_sub.split("/") if p and p not in (".", "..")] if rel_sub else []
                                    dst = folder_root.joinpath(*sub_parts, fname)
                                    dst.parent.mkdir(parents=True, exist_ok=True)
                                    exp_sz = int(f_info.get("size") or 0)

                                    _set_folder_file_meta(idx, "downloading", fname, exp_sz)
                                    _refresh_folder_progress(f"{done_or_skipped}/{total_files} ({folder_concurrency} //) : {fname}")

                                    rel_dst = str(dst.relative_to(folder_root))
                                    if dst.exists() or dst.is_symlink():
                                        c_act = str(cur_check.get("conflict_action") or "").strip().lower()
                                        if not c_act and not (not dst.is_symlink() and exp_sz > 0 and dst.stat().st_size == exp_sz):
                                            async with state_lock:
                                                if item_id in torrents_db:
                                                    torrents_db[item_id]["state"] = "conflict"
                                                    torrents_db[item_id]["dlspeed"] = 0
                                                    torrents_db[item_id]["conflict_info"] = {
                                                        "files": [{"name": fname, "dst": str(dst)}],
                                                        "total": 1,
                                                        "detected_at": int(time.time()),
                                                    }
                                                    save_state()
                                            abort_exc = TransferAbortedError("Conflit fichier existant")
                                            try:
                                                from app.notifications import notifier
                                                await notifier.notify_file_conflict(item_id, clean_name, [{"name": fname, "dst": str(dst)}], 1)
                                            except Exception:
                                                pass
                                            return
                                        elif c_act == "skip":
                                            _set_folder_file_meta(idx, "skipped", fname, exp_sz, err_val="Fichier existant ignoré", rel_path_val=rel_dst)
                                            file_done = True
                                            consecutive_errors = 0
                                            break
                                        elif c_act == "rename":
                                            dst = get_unique_file_path(dst)
                                            rel_dst = str(dst.relative_to(folder_root))
                                        elif not c_act and not dst.is_symlink() and exp_sz > 0 and dst.stat().st_size == exp_sz:
                                            total_copied += exp_sz
                                            final_linked_paths.append(str(dst))
                                            _set_folder_file_meta(idx, "done", fname, exp_sz, rel_path_val=rel_dst)
                                            file_done = True
                                            consecutive_errors = 0
                                            break

                                    f_tmp = dst.with_name(f".{dst.name}.{item_id[:8]}.part")

                                    def folder_on_progress(bytes_copied: int, file_exp: int, instant_speed: float, _idx: int = idx):
                                        cur = torrents_db.get(item_id)
                                        if not cur or int(cur.get("restart_nonce") or 0) != expected_nonce or cur.get("state") == "pausedDL":
                                            raise TransferAbortedError("Téléchargement DDL annulé ou mis en pause")
                                        active_speeds[_idx] = instant_speed
                                        active_fracs[_idx] = min(1.0, bytes_copied / file_exp) if file_exp > 0 else 0.0
                                        _refresh_folder_progress()

                                    copied_f, _ = await asyncio.to_thread(
                                        download_http_file_chunked,
                                        str(f_info["link"]),
                                        dst,
                                        f_tmp,
                                        speed_limit_bytes,
                                        exp_sz,
                                        folder_on_progress,
                                    )
                                    total_copied += copied_f
                                    if copied_f > 0:
                                        recent_bytes.append((time.time(), copied_f))
                                    final_linked_paths.append(str(dst))
                                    _set_folder_file_meta(idx, "done", fname, copied_f or exp_sz, rel_path_val=rel_dst)
                                    file_done = True
                                    consecutive_errors = 0
                                    break
                                except TransferAbortedError as t_abort:
                                    abort_exc = t_abort
                                    return
                                except Exception as f_err:
                                    file_err = f_err
                                    last_file_err = f_err
                                    err_lower = str(f_err).lower()
                                    is_rate_limit = (
                                        "too many concurrent" in err_lower
                                        or "429" in err_lower
                                        or "rate limit" in err_lower
                                    )
                                    is_stall_timeout = (
                                        "timed out" in err_lower
                                        or "timeout" in err_lower
                                        or "débit nul" in err_lower
                                        or "bloqué" in err_lower
                                    )
                                    attempt += 1
                                    if is_rate_limit:
                                        max_attempts = max(max_attempts, 6)
                                        if attempt < max_attempts:
                                            await asyncio.sleep(5.0)
                                    elif is_stall_timeout:
                                        # Fichier bloqué / à 0 trop longtemps : on ignore et on passe au suivant
                                        break
                                    elif attempt < max_attempts:
                                        await asyncio.sleep(2.0)
                                finally:
                                    active_speeds.pop(idx, None)
                                    active_fracs.pop(idx, None)

                            done_or_skipped += 1
                            if not file_done:
                                skipped_count += 1
                                consecutive_errors += 1
                                _set_folder_file_meta(idx, "skipped", err_val=str(file_err or "Erreur")[:120])
                                logger.warning(
                                    f"Fichier ignoré ({idx + 1}/{total_files}) dans {clean_name} : {file_err}"
                                )
                                if consecutive_errors >= 15 and abort_exc is None:
                                    abort_exc = RuntimeError(
                                        f"Trop d'erreurs consécutives ({consecutive_errors}) — dossier interrompu : {file_err}"
                                    )
                                    break
                            files_since_save += 1
                            if files_since_save >= 20:
                                files_since_save = 0
                                async with state_lock:
                                    save_state()
                            _refresh_folder_progress()
                        finally:
                            active_folder_files.discard(f"{item_id}:{idx}")
                            idx_queue.task_done()

                await asyncio.gather(*[_folder_worker() for _ in range(folder_concurrency)])
                if abort_exc is not None:
                    raise abort_exc

                if not final_linked_paths and skipped_count > 0:
                    raise RuntimeError(f"Aucun fichier téléchargé ({skipped_count} erreur(s)) : {last_file_err}")

                duration = max(0.001, time.time() - t_ad_start)
                final_content_path = str(folder_root)
                if item_id in torrents_db:
                    torrents_db[item_id]["retry_status"] = ""
                    if skipped_count > 0:
                        torrents_db[item_id]["cloud_status"] = (
                            f"AllDebrid ({len(final_linked_paths)}/{total_files} • {skipped_count} ignoré(s))"
                        )
            elif is_mega:
                final_content_path, final_linked_paths, total_copied, duration = await asyncio.to_thread(
                    download_mega_files,
                    item_snapshot["mega_info"],
                    target_dir,
                    item_id,
                    speed_limit_bytes,
                    on_progress,
                )
            else:
                if target_file.exists() or target_file.is_symlink():
                    c_act = str(item_snapshot.get("conflict_action") or "").strip().lower()
                    if not c_act:
                        async with state_lock:
                            if item_id in torrents_db:
                                torrents_db[item_id]["state"] = "conflict"
                                torrents_db[item_id]["dlspeed"] = 0
                                torrents_db[item_id]["conflict_info"] = {
                                    "files": [{"name": target_file.name, "dst": str(target_file)}],
                                    "total": 1,
                                    "detected_at": int(time.time()),
                                }
                                save_state()
                        logger.info(f"Conflit fichier existant détecté pour DDL [{item_id[:8]}] : {target_file}")
                        try:
                            from app.notifications import notifier
                            await notifier.notify_file_conflict(item_id, clean_name, [{"name": target_file.name, "dst": str(target_file)}], 1)
                        except Exception:
                            pass
                        return
                    elif c_act == "skip":
                        now_done = int(time.time())
                        async with state_lock:
                            if item_id in torrents_db:
                                torrents_db[item_id].pop("conflict_action", None)
                                torrents_db[item_id].pop("conflict_info", None)
                                torrents_db[item_id].update({
                                    "name": clean_name,
                                    "progress": 1.0,
                                    "dlspeed": 0,
                                    "state": "pausedUP",
                                    "transfer_mode": "download",
                                    "save_path": str(target_dir),
                                    "content_path": str(target_file),
                                    "linked_paths": [],
                                    "completion_on": now_done,
                                    "cloud_status": "Ignoré (fichier existant)",
                                    "error_msg": "",
                                })
                                save_state()
                        logger.info(f"Fichier DDL existant ignoré [{item_id[:8]}] : {target_file}")
                        return
                    elif c_act == "rename":
                        target_file = get_unique_file_path(target_file)
                        tmp_file = target_file.with_name(f".{target_file.name}.{item_id[:8]}.part")

                total_copied, duration = await asyncio.to_thread(
                    download_http_file_chunked,
                    download_url,
                    target_file,
                    tmp_file,
                    speed_limit_bytes,
                    total_expected,
                    on_progress,
                )
                final_content_path = str(target_file)
                final_linked_paths = [str(target_file)]

            now_done = int(time.time())
            avg_speed = int(total_copied / duration) if duration > 0 and total_copied > 0 else 0

            stale_ddl_abort = False
            async with state_lock:
                cur_item = torrents_db.get(item_id)
                if not cur_item or int(cur_item.get("restart_nonce") or 0) != expected_nonce:
                    stale_ddl_abort = True
                else:
                    settings_db["last_download_stat"] = {
                        "name": clean_name,
                        "size": total_copied,
                        "duration": round(duration, 1),
                        "avg_speed": avg_speed,
                        "timestamp": now_done,
                    }
                    _update_global_download_stat(total_copied, duration)
                    cur_item.pop("force_start", None)
                    cur_item.update(
                        {
                            "name": clean_name,
                            "size": total_copied,
                            "progress": 1.0,
                            "dlspeed": 0,
                            "avg_speed": avg_speed,
                            "state": "pausedUP",
                            "transfer_mode": "download",
                            "save_path": str(target_dir),
                            "content_path": final_content_path,
                            "linked_paths": final_linked_paths,
                            "files_linked": len(final_linked_paths),
                            "completion_on": now_done,
                            "error_msg": "",
                        }
                    )
                    save_state()
            if stale_ddl_abort:
                remove_local_artifacts({
                    "hash": item_id,
                    "save_path": str(target_dir),
                    "content_path": final_content_path,
                    "linked_paths": final_linked_paths,
                })
                logger.info(f"Téléchargement DDL obsolète ignoré pour {clean_name} ({item_id[:8]}).")
                return

            speed_str = (
                f"{avg_speed / (1024*1024):.2f} Mo/s"
                if avg_speed >= 1024 * 1024
                else f"{avg_speed / 1024:.1f} Ko/s"
            )
            logger.info(f"Fichier DDL téléchargé -> {target_file} (Vitesse moy : {speed_str} en {duration:.1f}s)")

            try:
                if tg_tracker:
                    await tg_tracker.complete(
                        total_copied=total_copied,
                        duration=round(duration, 1),
                        avg_speed=avg_speed,
                    )
                else:
                    from app.notifications import notifier
                    await notifier.notify_download_complete(
                        name=clean_name,
                        category=item_snapshot.get("category", ""),
                        mode="download",
                        size_bytes=total_copied,
                        duration=round(duration, 1),
                        avg_speed=avg_speed,
                    )
            except Exception as notif_err:
                logger.warning(f"Worker: erreur notif download complete DDL : {notif_err}")

        except TransferAbortedError:
            logger.info(f"Téléchargement DDL interrompu/mis en pause pour {item_snapshot.get('name')} ({item_id[:8]}).")
            async with state_lock:
                cur_it = torrents_db.get(item_id)
                if cur_it:
                    cur_it["dlspeed"] = 0
                    cur_it.pop("force_start", None)
                    if isinstance(cur_it.get("folder_files"), list):
                        for ff_item in cur_it["folder_files"]:
                            if ff_item.get("status") == "downloading":
                                ff_item["status"] = "pending"
                    save_state()
            if tmp_file and tmp_file.exists():
                try:
                    tmp_file.unlink(missing_ok=True)
                except OSError:
                    pass
        except Exception as exc:
            logger.error(f"Erreur téléchargement DDL pour {item_snapshot.get('name')} : {exc}")
            if tg_tracker:
                try:
                    await tg_tracker.fail(str(exc))
                except Exception:
                    pass
            async with state_lock:
                if item_id in torrents_db:
                    torrents_db[item_id]["state"] = "error"
                    torrents_db[item_id]["dlspeed"] = 0
                    torrents_db[item_id]["error_msg"] = f"Erreur DDL : {exc}"
                    torrents_db[item_id].pop("force_start", None)
                    save_state()
            try:
                from app.notifications import notifier
                await notifier.notify_error(
                    title=f"Erreur DDL : {item_snapshot.get('name')}",
                    message=str(exc),
                )
            except Exception:
                pass
        finally:
            copying_hashes.discard(item_id)
            active_downloads.discard(item_id)
            active_folder_items.discard(item_id)

    last_import_check: Dict[str, int] = {}

    async with httpx.AsyncClient() as client:
        async def _safe_health_check() -> None:
            try:
                await check_alldebrid_api_health(client)
            except Exception as health_err:
                logger.warning(f"Erreur vérification santé API initiale : {health_err}")

        asyncio.create_task(_safe_health_check(), name="OmniSym-InitialHealthCheck")

        async with state_lock:
            reset_cnt = 0
            for it in torrents_db.values():
                if it.get("state") in ("queued", "copying", "checkingDL", "resolving", "conflict") and int(it.get("dlspeed") or 0) != 0:
                    it["dlspeed"] = 0
                    reset_cnt += 1
            if reset_cnt:
                save_state()

        while True:
            poll_interval = max(1.5, float(settings_db.get("poll_interval", 3.0)))
            mount_timeout = int(settings_db.get("mount_timeout", 60))
            try:
                now_ts = int(time.time())

                # Rafraîchissement périodique du statut API AllDebrid (toutes les 60s)
                if now_ts - int(api_health.get("last_check") or 0) >= 60:
                    await check_alldebrid_api_health(client)

                if settings_db.get("auto_clean_import"):
                    moved_hashes: List[str] = []
                    moved_ad_ids: List[int] = []
                    async with state_lock:
                        for h, item in list(torrents_db.items()):
                            if item.get("state") in ("pausedUP", "stalledUP"):
                                comp_ts = int(item.get("completion_on") or 0)
                                if comp_ts <= 0 or (now_ts - comp_ts) < 15:
                                    continue
                                if (now_ts - last_import_check.get(h, 0)) < 30:
                                    continue
                                last_import_check[h] = now_ts
                                if is_already_imported_by_arr(item):
                                    moved_hashes.append(h)
                                    last_import_check.pop(h, None)
                                    if (
                                        settings_db.get("delete_on_provider")
                                        and item.get("ad_id")
                                        and not item.get("deleted_on_ad")
                                    ):
                                        moved_ad_ids.append(int(item["ad_id"]))
                                    remove_local_artifacts(item)
                                    torrents_db.pop(h, None)
                        if moved_hashes:
                            save_state()

                    if moved_hashes:
                        logger.info(f"Auto-nettoyage après import : {len(moved_hashes)} torrent(s) purgé(s).")
                    if moved_ad_ids and settings_db.get("api_key"):
                        for ad_id in moved_ad_ids:
                            await alldebrid_delete_magnet(client, ad_id)

                async with state_lock:
                    active_items = [
                        (h, dict(item))
                        for h, item in torrents_db.items()
                        if item["state"] not in ("pausedUP", "stalledUP", "pausedDL", "error", "conflict")
                        and h not in copying_hashes
                    ]

                if not active_items or not settings_db.get("api_key"):
                    await _sleep_or_wake(poll_interval)
                    continue

                max_concurrent = max(1, int(settings_db.get("max_concurrent_downloads", 3)))

                # 1. Traitement des liens DDL directs
                ddl_items = [(h, item) for h, item in active_items if item.get("is_ddl")]
                for ddl_h, ddl_item in ddl_items:
                    if ddl_h in copying_hashes:
                        continue
                    # Débridage si en attente de résolution
                    if ddl_item.get("state") == "resolving":
                        orig_url = ddl_item.get("original_url", "")
                        mega_parsed = parse_mega_url(orig_url)
                        mega_info: Optional[Dict[str, Any]] = None
                        link_info: Optional[Dict[str, Any]] = None
                        redirect_links: List[str] = []
                        try:
                            if _is_redirector_or_folder_url(orig_url):
                                logger.info(f"Conversion dossier/redirecteur via AllDebrid [{ddl_h[:8]}]...")
                                try:
                                    redirect_links = await alldebrid_expand_redirector(client, orig_url)
                                except Exception as redir_err:
                                    if mega_parsed:
                                        logger.warning(
                                            f"AllDebrid redirector indisponible pour Mega [{ddl_h[:8]}] ({redir_err}) -> fallback natif Mega.nz"
                                        )
                                        mega_info = await asyncio.to_thread(resolve_mega_link, orig_url)
                                    else:
                                        raise
                            else:
                                logger.info(f"Débridage du lien DDL [{ddl_h[:8]}]...")
                                try:
                                    link_info = await alldebrid_unlock_link(
                                        client, orig_url, password=ddl_item.get("password")
                                    )
                                except Exception as ad_err:
                                    # Tenter /link/redirector si le lien est en réalité un dossier/redirecteur
                                    try:
                                        redirect_links = await alldebrid_expand_redirector(client, orig_url)
                                    except Exception:
                                        redirect_links = []
                                    if not redirect_links:
                                        if mega_parsed:
                                            logger.warning(
                                                f"AllDebrid indisponible pour Mega [{ddl_h[:8]}] ({ad_err}) -> fallback natif Mega.nz"
                                            )
                                            mega_info = await asyncio.to_thread(resolve_mega_link, orig_url)
                                        else:
                                            raise ad_err

                            if redirect_links and len(redirect_links) == 1 and not mega_info:
                                link_info = await alldebrid_unlock_link(
                                    client, redirect_links[0], password=ddl_item.get("password")
                                )
                                redirect_links = []

                            if redirect_links:
                                folder_name = ddl_item.get("name") or "dossier_ddl"
                                folder_size = 0
                                folder_files: List[Dict[str, Any]] = [
                                    {"name": f"Fichier #{i + 1}", "size": 0, "status": "pending"}
                                    for i in range(len(redirect_links))
                                ]
                                if mega_parsed:
                                    try:
                                        m_meta = await asyncio.to_thread(resolve_mega_link, orig_url)
                                        if m_meta.get("name"):
                                            folder_name = str(m_meta["name"])
                                        folder_size = int(m_meta.get("size") or 0)
                                        m_files = m_meta.get("files") or []
                                        for i, mf in enumerate(m_files[: len(folder_files)]):
                                            folder_files[i] = {
                                                "name": str(mf.get("rel_path") or folder_files[i]["name"]),
                                                "size": int(mf.get("size") or 0),
                                                "status": "pending",
                                            }
                                    except Exception:
                                        pass
                                upd_fields = {
                                    "name": folder_name,
                                    "size": folder_size,
                                    "download_url": "",
                                    "is_mega": False,
                                    "is_ad_folder": True,
                                    "ad_redirect_links": redirect_links,
                                    "folder_files": folder_files,
                                    "state": "queued",
                                    "dlspeed": 0,
                                    "is_debrided": True,
                                    "cloud_status": f"AllDebrid ({len(redirect_links)} fichiers)",
                                    "error_msg": "",
                                }
                                logger.info(
                                    f"Dossier débridé via AllDebrid [{ddl_h[:8]}] : {folder_name} ({len(redirect_links)} lien(s))"
                                )
                            elif mega_info:
                                folder_files_m = [
                                    {
                                        "name": str(mf.get("rel_path") or f"Fichier #{i + 1}"),
                                        "size": int(mf.get("size") or 0),
                                        "status": "pending",
                                    }
                                    for i, mf in enumerate(mega_info.get("files") or [])
                                ]
                                upd_fields = {
                                    "name": mega_info.get("name") or ddl_item.get("name"),
                                    "size": int(mega_info.get("size") or 0),
                                    "download_url": "",
                                    "is_mega": True,
                                    "is_ad_folder": False,
                                    "mega_info": mega_info,
                                    "folder_files": folder_files_m,
                                    "state": "queued",
                                    "dlspeed": 0,
                                    "is_debrided": True,
                                    "cloud_status": "Mega.nz (Natif)",
                                    "error_msg": "",
                                }
                                logger.info(
                                    f"Mega.nz résolu [{ddl_h[:8]}] : {upd_fields['name']} ({len(mega_info.get('files', []))} fichier(s))"
                                )
                            else:
                                assert link_info is not None
                                upd_fields = {
                                    "name": link_info.get("filename") or ddl_item.get("name"),
                                    "size": link_info.get("size") or 0,
                                    "download_url": link_info.get("link") or "",
                                    "is_mega": False,
                                    "is_ad_folder": False,
                                    "state": "queued",
                                    "dlspeed": 0,
                                    "is_debrided": True,
                                    "cloud_status": "Débridé",
                                    "error_msg": "",
                                }
                                logger.info(f"Lien DDL débridé [{ddl_h[:8]}] : {link_info.get('filename')}")

                            async with state_lock:
                                if ddl_h in torrents_db:
                                    torrents_db[ddl_h].update(upd_fields)
                                    save_state()
                            ddl_item.update(upd_fields)
                        except Exception as unlock_err:
                            logger.warning(f"Échec débridage DDL [{ddl_h[:8]}] : {unlock_err}")
                            async with state_lock:
                                if ddl_h in torrents_db:
                                    torrents_db[ddl_h]["state"] = "error"
                                    torrents_db[ddl_h]["error_msg"] = f"Échec débridage : {unlock_err}"
                                    save_state()
                            continue

                    # Téléchargement si prêt et slot dispo (inclut reprise auto d'un état 'copying' orphelin)
                    if ddl_item.get("state") in ("queued", "downloading", "copying") and (
                        ddl_item.get("download_url") or ddl_item.get("is_mega") or ddl_item.get("is_ad_folder")
                    ):
                        if bool(ddl_item.get("force_start")) or _total_active_slots() < max_concurrent:
                            copying_hashes.add(ddl_h)
                            active_downloads.add(ddl_h)
                            if ddl_item.get("is_ad_folder"):
                                active_folder_items.add(ddl_h)
                            _, ddl_dest = resolve_service(ddl_item.get("category", ""))
                            if ddl_item.get("save_path"):
                                ddl_dest = Path(ddl_item["save_path"])
                            entry_copy = dict(ddl_item)
                            asyncio.create_task(_run_ddl_download(client, ddl_h, entry_copy, ddl_dest))
                        else:
                            async with state_lock:
                                if _mark_queued_locked(ddl_h):
                                    save_state()

                # 2. Traitement des torrents
                torrent_items = [(h, item) for h, item in active_items if not item.get("is_ddl")]
                tracked_ids = [
                    int(item["ad_id"])
                    for _, item in torrent_items
                    if item.get("ad_id") and str(item.get("ad_id")).isdigit()
                ]
                statuses = await alldebrid_get_statuses(client, tracked_ids) if tracked_ids else {}

                for info_hash, item in torrent_items:
                    if info_hash in copying_hashes:
                        continue
                    ad_id = int(item.get("ad_id") or 0)
                    if not ad_id or ad_id not in statuses:
                        missing_cnt = int(item.get("missing_count", 0)) + 1
                        async with state_lock:
                            if info_hash in torrents_db:
                                torrents_db[info_hash]["missing_count"] = missing_cnt
                        if missing_cnt < 3:
                            logger.warning(f"ID={ad_id} ({info_hash[:8]}) introuvable chez le fournisseur (tentative {missing_cnt}/3)...")
                        else:
                            err_text = "Torrent introuvable ou supprimé chez le fournisseur Debrid"
                            async with state_lock:
                                if info_hash in torrents_db:
                                    torrents_db[info_hash]["state"] = "error"
                                    torrents_db[info_hash]["error_msg"] = err_text
                                    save_state()
                            logger.error(f"Échec Debrid [{info_hash[:8]}] : {err_text} (ID={ad_id})")
                            try:
                                from app.notifications import notifier
                                await notifier.notify_error(f"Échec débridage : {item.get('name') or info_hash[:8]}", err_text)
                            except Exception:
                                pass
                        continue

                    # Réinitialiser le compteur d'absence si le torrent réapparaît
                    if item.get("missing_count"):
                        async with state_lock:
                            if info_hash in torrents_db:
                                torrents_db[info_hash]["missing_count"] = 0

                    ad_info = statuses[ad_id]
                    status_code = int(ad_info.get("statusCode", 0))
                    raw_ad_fname = str(ad_info.get("filename") or "").strip()
                    # Protéger le nom de la release pour ne pas écraser un vrai nom avec un hash brut
                    if is_hash_name(raw_ad_fname, info_hash) and not is_hash_name(item.get("name"), info_hash):
                        ad_filename = item["name"]
                    else:
                        ad_filename = raw_ad_fname or item["name"]

                    ad_size = int(ad_info.get("size") or item.get("size") or 0)
                    ad_status_str = str(ad_info.get("status") or "").strip()
                    ad_status_lower = ad_status_str.lower()

                    is_error = (
                        status_code >= 5
                        or status_code < 0
                        or "error" in ad_status_lower
                        or "fail" in ad_status_lower
                        or "dead" in ad_status_lower
                        or "invalid" in ad_status_lower
                        or bool(ad_info.get("error"))
                    )

                    # 1. Option fail_uncached : échec immédiat si non présent dans le cloud Debrid
                    fail_uncached = bool(settings_db.get("fail_uncached", False))
                    if (
                        not is_error
                        and fail_uncached
                        and status_code != 4
                        and not item.get("is_debrided")
                        and not item.get("debrid_cached")
                    ):
                        is_error = True
                        ad_status_str = "Torrent non disponible en cache Debrid (fail_uncached activé)"

                    # 2. Timeout métadonnées magnet (lorsque le nom reste un hash ou en attente)
                    magnet_timeout = int(settings_db.get("magnet_timeout", 300))
                    added_on = int(item.get("added_on") or now_ts)
                    metadata_since = int(item.get("metadata_since") or added_on)
                    age = now_ts - metadata_since
                    is_waiting_metadata = (
                        status_code != 4
                        and not item.get("is_debrided")
                        and (
                            is_hash_name(ad_filename, info_hash)
                            or is_hash_name(item.get("name"), info_hash)
                            or ad_status_lower in ("magnet_conversion", "magnet_conversion_in_progress", "waiting_files_selection")
                            or (ad_size == 0 and ad_status_lower in ("processing", "queue", "queued", "waiting", "in_queue"))
                        )
                    )
                    if not is_error and is_waiting_metadata and magnet_timeout > 0 and age >= magnet_timeout:
                        is_error = True
                        ad_status_str = f"Timeout métadonnées ({magnet_timeout}s) : impossible de résoudre le magnet (aucun seeder)"

                    # 3. Timeout torrent bloqué / stalled (aucune progression avec 0 seeder ou vitesse nulle)
                    stalled_timeout = int(settings_db.get("stalled_timeout", 900))
                    curr_downloaded = int(ad_info.get("downloaded") or 0)
                    curr_speed = int(ad_info.get("downloadSpeed") or 0)
                    seeders = int(ad_info.get("seeders") or 0)
                    prev_downloaded = int(item.get("last_downloaded_bytes") or 0)
                    last_progress_ts = float(item.get("last_progress_ts") or added_on)

                    if curr_downloaded > prev_downloaded or curr_speed > 0:
                        last_progress_ts = float(now_ts)
                        async with state_lock:
                            if info_hash in torrents_db:
                                torrents_db[info_hash]["last_progress_ts"] = last_progress_ts
                                torrents_db[info_hash]["last_downloaded_bytes"] = curr_downloaded

                    if not is_error and status_code != 4 and not item.get("is_debrided") and stalled_timeout > 0:
                        stalled_duration = now_ts - last_progress_ts
                        if stalled_duration >= stalled_timeout and (seeders == 0 or curr_speed == 0):
                            is_error = True
                            ad_status_str = f"Timeout téléchargement ({stalled_timeout // 60} min) : torrent bloqué sans progression/seeder sur Debrid"

                    if is_error:
                        err_text = ad_status_str or "Erreur Fournisseur Debrid"
                        async with state_lock:
                            if info_hash in torrents_db:
                                torrents_db[info_hash]["state"] = "error"
                                torrents_db[info_hash]["error_msg"] = err_text
                                save_state()
                        logger.warning(f"Échec Debrid [{info_hash[:8]}] : {err_text}")
                        if ad_id and not item.get("deleted_on_ad"):
                            try:
                                await alldebrid_delete_magnet(client, ad_id)
                                async with state_lock:
                                    if info_hash in torrents_db:
                                        torrents_db[info_hash]["deleted_on_ad"] = True
                                        save_state()
                            except Exception as exc:
                                logger.debug(f"Impossible de supprimer le torrent en échec ID={ad_id} sur Debrid : {exc}")
                        try:
                            from app.notifications import notifier
                            await notifier.notify_error(f"Échec débridage : {ad_filename}", err_text)
                        except Exception:
                            pass
                        continue

                    if status_code != 4:
                        downloaded = int(ad_info.get("downloaded") or 0)
                        progress = (downloaded / ad_size) if ad_size > 0 else 0.1
                        seeders = int(ad_info.get("seeders") or 0)
                        cloud_speed = int(ad_info.get("downloadSpeed") or 0)
                        async with state_lock:
                            if info_hash in torrents_db and torrents_db[info_hash]["state"] != "pausedDL":
                                torrents_db[info_hash]["name"] = ad_filename
                                torrents_db[info_hash]["size"] = ad_size
                                torrents_db[info_hash]["progress"] = min(0.99, round(progress, 4))
                                torrents_db[info_hash]["state"] = "downloading"
                                torrents_db[info_hash]["dlspeed"] = 0
                                torrents_db[info_hash]["is_debrided"] = False
                                torrents_db[info_hash]["debrid_cached"] = False
                                torrents_db[info_hash]["seeders"] = seeders
                                torrents_db[info_hash]["cloud_speed"] = cloud_speed
                                torrents_db[info_hash]["cloud_status"] = ad_status_str or "Téléchargement cloud"
                                save_state()
                        continue

                    mode, dest_dir = resolve_service(item.get("category", ""))
                    if item.get("transfer_mode") in ("download", "symlink"):
                        mode = item["transfer_mode"]
                    if item.get("save_path"):
                        dest_dir = Path(item["save_path"])
                    ready_since = item.get("ready_since") or now_ts
                    async with state_lock:
                        if info_hash in torrents_db and torrents_db[info_hash]["state"] != "pausedDL":
                            torrents_db[info_hash]["ready_since"] = ready_since
                            torrents_db[info_hash]["name"] = ad_filename
                            torrents_db[info_hash]["size"] = ad_size
                            torrents_db[info_hash]["progress"] = 0.99
                            torrents_db[info_hash]["transfer_mode"] = mode
                            torrents_db[info_hash]["save_path"] = str(dest_dir)
                            torrents_db[info_hash]["state"] = "checkingDL"
                            torrents_db[info_hash]["dlspeed"] = 0
                            torrents_db[info_hash]["is_debrided"] = True
                            torrents_db[info_hash]["cloud_status"] = "Débridé"
                            save_state()

                    retry_attempt = int(item.get("rclone_retry_attempt") or 0)
                    next_retry_ts = float(item.get("rclone_next_retry_ts") or 0.0)
                    total_delays = len(RCLONE_RETRY_DELAYS)

                    # Si un prochain essai est planifié dans le futur, décompter sans appel disque/réseau lourd
                    if next_retry_ts > now_ts:
                        rem = max(1, int(next_retry_ts - now_ts))
                        status_str = f"Attente montage rclone (tentative {retry_attempt}/{total_delays} • dans {rem}s)"
                        async with state_lock:
                            if info_hash in torrents_db:
                                torrents_db[info_hash]["retry_status"] = status_str
                                torrents_db[info_hash]["rclone_retry_total"] = total_delays
                                save_state()
                        continue

                    # Si c'est une retentative (retry_attempt > 0), forcer un rafraîchissement VFS rclone
                    if retry_attempt > 0:
                        await refresh_rclone_vfs("magnets")

                    links = ad_info.get("links") or []
                    expected_files = [lnk.get("filename", "") for lnk in links if isinstance(lnk, dict)]
                    if not expected_files:
                        expected_files = await alldebrid_get_magnet_files(client, ad_id)

                    mounted_files = await asyncio.to_thread(find_mounted_files, ad_filename, expected_files, ad_id)

                    if not mounted_files:
                        waited = int(now_ts - ready_since)
                        new_attempt = retry_attempt + 1

                        if new_attempt <= total_delays:
                            delay = RCLONE_RETRY_DELAYS[new_attempt - 1]
                            next_ts = now_ts + delay
                            status_str = f"Attente montage rclone (tentative {new_attempt}/{total_delays} • dans {delay}s)"
                            async with state_lock:
                                if info_hash in torrents_db:
                                    torrents_db[info_hash]["rclone_retry_attempt"] = new_attempt
                                    torrents_db[info_hash]["rclone_next_retry_ts"] = next_ts
                                    torrents_db[info_hash]["rclone_retry_total"] = total_delays
                                    torrents_db[info_hash]["retry_status"] = status_str
                                    save_state()
                            logger.info(
                                f"Fichiers non trouvés dans rclone pour '{ad_filename}' ({waited}s). "
                                f"Programmation tentative {new_attempt}/{total_delays} dans {delay}s"
                            )
                            # Invalidation proactive du cache VFS rclone en tâche de fond
                            asyncio.create_task(refresh_rclone_vfs("magnets"))
                            continue
                        else:
                            # Toutes les tentatives sont épuisées
                            async with state_lock:
                                if info_hash in torrents_db:
                                    torrents_db[info_hash]["state"] = "error"
                                    torrents_db[info_hash]["rclone_retry_attempt"] = 0
                                    torrents_db[info_hash]["rclone_next_retry_ts"] = 0.0
                                    torrents_db[info_hash]["retry_status"] = ""
                                    torrents_db[info_hash]["error_msg"] = (
                                        f"Introuvable dans rclone après {total_delays} tentatives ({waited}s)"
                                    )
                                    save_state()
                            logger.error(f"Timeout rclone après {total_delays} tentatives ({waited}s) pour {ad_filename}")
                            try:
                                from app.notifications import notifier
                                await notifier.notify_error(
                                    f"Timeout Rclone : {ad_filename}",
                                    f"Fichier introuvable dans le montage après {total_delays} tentatives ({waited}s)."
                                )
                            except Exception:
                                pass
                            continue

                    # Fichiers trouvés avec succès ! Nettoyage des indicateurs de retry
                    if retry_attempt > 0 or item.get("retry_status"):
                        async with state_lock:
                            if info_hash in torrents_db:
                                torrents_db[info_hash]["rclone_retry_attempt"] = 0
                                torrents_db[info_hash]["rclone_next_retry_ts"] = 0.0
                                torrents_db[info_hash]["rclone_retry_total"] = total_delays
                                torrents_db[info_hash]["retry_status"] = ""
                                save_state()

                    # Peupler folder_files une seule fois pour les packs torrents multi-fichiers (sans scan disque périodique)
                    if len(mounted_files) > 1 and not item.get("folder_files"):
                        link_sizes = {
                            str(lnk.get("filename") or ""): int(lnk.get("size") or 0)
                            for lnk in links
                            if isinstance(lnk, dict) and lnk.get("filename")
                        }
                        pack_files = [
                            {
                                "name": mf.name,
                                "size": link_sizes.get(mf.name, 0),
                                "status": "pending",
                            }
                            for mf in mounted_files
                        ]
                        async with state_lock:
                            if info_hash in torrents_db and not torrents_db[info_hash].get("folder_files"):
                                torrents_db[info_hash]["folder_files"] = pack_files
                                save_state()
                        item["folder_files"] = pack_files

                    entry_copy = dict(item, name=ad_filename, size=ad_size)
                    async with state_lock:
                        root_path, planned_pairs = plan_torrent_destinations(entry_copy, mounted_files, dest_dir)
                        if (
                            len(mounted_files) > 1
                            and (entry_copy.get("subfolder_mode") or "none").strip().lower() == "none"
                            and not entry_copy.get("target_folder")
                        ):
                            entry_copy["target_folder"] = str(root_path)
                            if info_hash in torrents_db:
                                torrents_db[info_hash]["target_folder"] = str(root_path)
                                save_state()

                    # Détection non bloquante de fichiers identiques déjà existants à la destination
                    # (désactivée pour les ajouts automatiques Radarr/Sonarr/Whisparr via /api/v2/torrents/add)
                    if not item.get("conflict_action") and not item.get("from_arr"):
                        conflicts = [
                            {"name": dst.name, "dst": str(dst)}
                            for _, dst in planned_pairs
                            if dst.exists() or dst.is_symlink()
                        ]
                        if conflicts:
                            async with state_lock:
                                if info_hash in torrents_db:
                                    torrents_db[info_hash]["state"] = "conflict"
                                    torrents_db[info_hash]["dlspeed"] = 0
                                    torrents_db[info_hash]["conflict_info"] = {
                                        "files": conflicts[:20],
                                        "total": len(conflicts),
                                        "detected_at": now_ts,
                                    }
                                    save_state()
                            logger.info(f"Conflit fichier existant détecté pour '{ad_filename}' ({len(conflicts)} fichier(s))")
                            try:
                                from app.notifications import notifier
                                await notifier.notify_file_conflict(info_hash, ad_filename, conflicts[:20], len(conflicts))
                            except Exception:
                                pass
                            continue

                    target_path = str(root_path) if len(mounted_files) > 1 else str(planned_pairs[0][1])

                    if mode == "symlink":
                        copying_hashes.add(info_hash)
                        asyncio.create_task(_run_transfer(client, info_hash, entry_copy, mounted_files, mode, dest_dir, target_path))
                    else:
                        # mode == "download" (DDL copie locale)
                        # Si un autre transfert écrit déjà vers exactement le même dossier cible, on attend qu'il termine
                        if target_path in active_target_paths:
                            async with state_lock:
                                if _mark_queued_locked(info_hash):
                                    save_state()
                            continue

                        if bool(item.get("force_start")) or _total_active_slots() < max_concurrent:
                            copying_hashes.add(info_hash)
                            active_downloads.add(info_hash)
                            active_target_paths.add(target_path)
                            async with state_lock:
                                if info_hash in torrents_db:
                                    torrents_db[info_hash]["state"] = "copying"
                                    save_state()
                            logger.info(f"Début copie locale ({len(mounted_files)} fichier(s)) -> {dest_dir} : {ad_filename}")
                            asyncio.create_task(_run_transfer(client, info_hash, entry_copy, mounted_files, mode, dest_dir, target_path))
                        else:
                            async with state_lock:
                                if _mark_queued_locked(info_hash):
                                    save_state()

            except Exception as exc:
                logger.error(f"Erreur boucle worker : {exc}", exc_info=True)

            await _sleep_or_wake(poll_interval)
