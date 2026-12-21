import os
import re
import shutil
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import httpx

from app.bencode import get_subfolder_name, sanitize_filename
from app.config import STATE_FILE, logger
from app.state import get_allowed_exts, get_ignored_exts, settings_db, torrents_db


def ensure_unique_target_dir(candidate: Path, exclude_hash: Optional[str] = None) -> Path:
    """
    Garantit un chemin de dossier unique : si le dossier existe déjà sur disque
    ou est utilisé par un autre élément actif/en file d'attente dans torrents_db,
    suffixe automatiquement avec _1, _2, ...
    """
    used_paths = set()
    excl = (exclude_hash or "").strip().lower()
    for h, it in list(torrents_db.items()):
        if excl and h.lower() == excl:
            continue
        if it.get("state") in ("pausedUP", "stalledUP", "error"):
            continue
        for key in ("content_path", "target_folder"):
            val = it.get(key)
            if val:
                used_paths.add(os.path.normpath(str(val)))
        if it.get("subfolder_mode") in ("auto", "manual") and it.get("save_path"):
            used_paths.add(os.path.normpath(str(it["save_path"])))

    def _is_taken(p: Path) -> bool:
        norm = os.path.normpath(str(p))
        return p.exists() or p.is_symlink() or norm in used_paths

    if not _is_taken(candidate):
        return candidate
    idx = 1
    while True:
        alt = candidate.parent / f"{candidate.name}_{idx}"
        if not _is_taken(alt):
            return alt
        idx += 1


def get_unique_file_path(dst: Path, reserved: Optional[set] = None) -> Path:
    """Retourne un chemin de fichier unique en suffixant le nom (_1, _2, ...) avant l'extension."""
    def _is_taken(p: Path) -> bool:
        norm = os.path.normpath(str(p))
        return p.exists() or p.is_symlink() or (reserved is not None and norm in reserved)

    if not _is_taken(dst):
        return dst
    stem = dst.stem
    suffix = dst.suffix
    idx = 1
    while True:
        alt = dst.parent / f"{stem}_{idx}{suffix}"
        if not _is_taken(alt):
            return alt
        idx += 1


def resolve_effective_save_dir(
    base_dir: Path,
    item_name: str,
    sub_mode: str,
    clean_custom: str = "",
    exclude_hash: Optional[str] = None,
) -> Tuple[Path, bool]:
    """
    Résout le dossier de destination effectif selon sub_mode (none/auto/manual)
    et garantit l'unicité du sous-dossier (_1, _2, ...) s'il existe déjà ou est utilisé.
    Retourne (chemin_resolu, subfolder_resolved).
    """
    if sub_mode == "manual" and clean_custom:
        cand = ensure_unique_target_dir(base_dir / clean_custom, exclude_hash=exclude_hash)
        cand.mkdir(parents=True, exist_ok=True)
        return cand, True
    if sub_mode == "auto":
        sub_name = get_subfolder_name(item_name)
        cand = ensure_unique_target_dir(base_dir / sub_name, exclude_hash=exclude_hash)
        cand.mkdir(parents=True, exist_ok=True)
        return cand, True
    base_dir.mkdir(parents=True, exist_ok=True)
    return base_dir, False


def simplify_name(name: str) -> str:
    """Normalise un nom de fichier/dossier pour comparaison souple (minuscules, sans ponctuation)."""
    if not name:
        return ""
    s = Path(name).stem.lower()
    return re.sub(r"[^a-z0-9]", "", s)


async def refresh_rclone_vfs(dir_name: str = "magnets") -> bool:
    """
    Déclenche une invalidation immédiate du cache VFS de rclone via son API Remote Control (RC).
    Permet à rclone de rafraîchir l'arborescence AllDebrid sans attendre l'expiration du dir-cache-time.
    """
    rc_url = settings_db.get("rclone_rc_url", "http://127.0.0.1:5572").rstrip("/")
    if not rc_url:
        return False
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.post(
                f"{rc_url}/vfs/refresh",
                json={"dir": dir_name, "recursive": "false"},
            )
            if resp.status_code == 200:
                logger.debug(f"Rclone VFS refresh OK pour le dossier '{dir_name}'")
                return True
            else:
                logger.warning(f"Rclone VFS refresh HTTP {resp.status_code} ({dir_name}): {resp.text}")
                return False
    except Exception as exc:
        logger.debug(f"Impossible de contacter l'API rclone RC ({rc_url}): {exc}")
        return False


class CPULoadMonitor:
    def __init__(self):
        self._lock = threading.Lock()
        self._last_total = self._last_idle = self._last_iowait = 0.0
        self._last_psi_s = self._last_psi_f = None
        self._last_check = 0.0
        self._cpu = self._iow = self._psi_s = self._psi_f = 0.0
        self._load1 = 0.0
        self._mem_avail = 100.0
        self._smooth_p = self._raw_p = 0.0
        self._last_log = 0.0
        self._log_active = False

    def _read_psi_io(self, elapsed: float) -> Tuple[float, float]:
        sp = fp = 0.0
        try:
            with open("/proc/pressure/io", "r") as f:
                lines = f.read().splitlines()
            for line in lines:
                ma = re.search(r"avg10=([0-9.]+)", line)
                mt = re.search(r"total=([0-9]+)", line)
                avg10 = float(ma.group(1)) if ma else 0.0
                tot = int(mt.group(1)) if mt else None
                if line.startswith("some"):
                    if tot is not None:
                        self._last_psi_s = tot
                    sp = avg10
                elif line.startswith("full"):
                    if tot is not None:
                        self._last_psi_f = tot
                    fp = avg10
        except Exception:
            pass
        return sp, fp

    def _read_mem_pct(self) -> float:
        try:
            mt = ma = 0.0
            with open("/proc/meminfo", "r") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        mt = float(line.split()[1])
                    elif line.startswith("MemAvailable:"):
                        ma = float(line.split()[1])
                    if mt > 0 and ma > 0:
                        break
            return max(0.0, min(100.0, (ma / mt) * 100.0)) if mt > 0 else 100.0
        except Exception:
            return 100.0

    def _sample(self, now: float) -> None:
        el = now - self._last_check if self._last_check > 0.0 else 0.0
        if el > 10.0:
            self._smooth_p = self._last_total = 0.0
            self._last_psi_s = self._last_psi_f = None
            el = 0.0
        try:
            with open("/proc/stat", "r") as f:
                parts = [float(x) for x in f.readline().split()[1:9]]
            idle_v = parts[3] if len(parts) > 3 else 0.0
            iow_v = parts[4] if len(parts) > 4 else 0.0
            tot_v = sum(parts)
            if self._last_total > 0.0 and tot_v > self._last_total:
                dt = tot_v - self._last_total
                di = max(0.0, idle_v - self._last_idle)
                dw = max(0.0, iow_v - self._last_iowait)
                self._cpu = max(0.0, min(100.0, (max(0.0, dt - di - dw) / dt) * 100.0))
                self._iow = max(0.0, min(100.0, (dw / dt) * 100.0))
            self._last_total, self._last_idle, self._last_iowait = tot_v, idle_v, iow_v
        except Exception:
            pass
        self._psi_s, self._psi_f = self._read_psi_io(el)
        try:
            with open("/proc/loadavg", "r") as f:
                self._load1 = float(f.read().split()[0])
        except Exception:
            pass
        self._mem_avail = self._read_mem_pct()
        self._last_check = now

    def get_metrics(self) -> Dict[str, float]:
        now = time.time()
        with self._lock:
            if self._last_check == 0.0 or now - self._last_check >= 0.8:
                self._sample(now)
            cores = max(1, os.cpu_count() or 4)
            return {"cpu_pct": self._cpu, "iowait_pct": self._iow, "psi_some": self._psi_s, "psi_full": self._psi_f, "load1": self._load1, "load_ratio": self._load1 / cores, "cores": float(cores), "mem_avail_pct": self._mem_avail, "raw_pressure": self._raw_p, "pressure": self._smooth_p}

    def get_cpu_percent(self) -> float:
        return self.get_metrics()["cpu_pct"]

    def get_throttle_pressure(self, cpu_threshold: float = 70.0) -> float:
        now = time.time()
        th = max(40.0, min(95.0, float(cpu_threshold or 70.0)))
        sens = max(0.75, min(1.30, th / 70.0))
        with self._lock:
            if self._last_check == 0.0 or now - self._last_check >= 0.8:
                self._sample(now)
                cores = max(1, os.cpu_count() or 4)
                lo = max(30.0, th - 5.0)
                if self._cpu <= lo:
                    p_cpu = 0.0
                elif self._cpu <= th:
                    p_cpu = 0.25 * ((self._cpu - lo) / max(1.0, th - lo))
                else:
                    p_cpu = min(1.0, 0.25 + 0.75 * ((self._cpu - th) / 20.0))
                p_iow = max(0.0, min(1.0, (self._iow - 18.0 * sens) / (32.0 * sens)))
                p_ps = max(0.0, min(1.0, (self._psi_s - 20.0 * sens) / (35.0 * sens)))
                p_pf = max(0.0, min(1.0, (self._psi_f - 12.0 * sens) / (28.0 * sens)))
                p_ld = max(0.0, min(1.0, ((self._load1 / cores) - 1.0 * sens) / (1.2 * sens)))
                p_mem = max(0.0, min(1.0, (15.0 - self._mem_avail) / 10.0))
                rp = max(p_cpu, p_iow, p_ps, p_pf, p_ld, p_mem)
                self._raw_p = rp
                if rp >= self._smooth_p:
                    self._smooth_p = 0.65 * rp + 0.35 * self._smooth_p
                else:
                    self._smooth_p = 0.15 * rp + 0.85 * self._smooth_p
                    if self._smooth_p < 0.04:
                        self._smooth_p = 0.0
            return self._smooth_p

    def maybe_log_state(self, pressure: float, total_cap_bps: int, streams: int) -> None:
        now = time.time()
        with self._lock:
            if pressure >= 0.15 and (not self._log_active or now - self._last_log >= 15.0):
                cores = max(1, os.cpu_count() or 4)
                cap_mb = total_cap_bps / 1048576.0 if total_cap_bps > 0 else 0.0
                logger.info(f"[ResourceGuard] ACTIVE | p={pressure:.2f} | cpu={self._cpu:.1f}% | iow={self._iow:.1f}% | psi={self._psi_s:.1f}/{self._psi_f:.1f}% | load={self._load1:.2f}/{cores} | mem={self._mem_avail:.1f}% | cap={cap_mb:.1f} MB/s ({streams} streams)")
                self._log_active, self._last_log = True, now
            elif pressure < 0.05 and self._log_active:
                logger.info(f"[ResourceGuard] RELEASED | cpu={self._cpu:.1f}% | iow={self._iow:.1f}% | psi={self._psi_s:.1f}/{self._psi_f:.1f}% | load={self._load1:.2f}")
                self._log_active, self._last_log = False, now


cpu_monitor = CPULoadMonitor()


def get_auto_cpu_threshold() -> int:
    """Détermine automatiquement le seuil CPU optimal en fonction du nombre de cœurs détectés."""
    try:
        cores = os.cpu_count() or 4
        if cores <= 2:
            return 60  # 1-2 cœurs : 60%
        elif cores <= 4:
            return 70  # 4 cœurs (ex: Intel N100, N5105, Celeron) : 70%
        elif cores <= 8:
            return 75  # 6-8 cœurs : 75%
        else:
            return 80  # 12+ cœurs : 80%
    except Exception:
        return 70


def apply_io_cpu_optimizations(fd_src: Optional[int] = None, fd_dst: Optional[int] = None) -> None:
    """Applique une priorité d'ordonnancement CPU réduite (+10) et informe le noyau d'un accès séquentiel."""
    try:
        if hasattr(os, "getpriority") and hasattr(os, "nice"):
            prio = os.getpriority(os.PRIO_PROCESS, 0)
            if prio < 10:
                os.nice(10 - prio)
    except Exception:
        pass

    if hasattr(os, "posix_fadvise"):
        try:
            if fd_src is not None:
                os.posix_fadvise(fd_src, 0, 0, os.POSIX_FADV_SEQUENTIAL)
            if fd_dst is not None:
                os.posix_fadvise(fd_dst, 0, 0, os.POSIX_FADV_SEQUENTIAL)
        except Exception:
            pass


_active_streams_lock = threading.Lock()
_active_throttled_streams = 0


@contextmanager
def _throttled_stream_slot():
    global _active_throttled_streams
    with _active_streams_lock:
        _active_throttled_streams += 1
    try:
        yield
    finally:
        with _active_streams_lock:
            _active_throttled_streams = max(0, _active_throttled_streams - 1)


def _configured_cpu_threshold() -> float:
    try:
        cfg = int(settings_db.get("throttle_cpu_threshold", 0))
    except (ValueError, TypeError):
        cfg = 0
    return float(cfg if cfg > 0 else get_auto_cpu_threshold())


def _effective_speed_limit_bytes(default_bytes: int = 0, resource_prot: bool = True, cpu_threshold: float = 70.0) -> Tuple[int, float, int]:
    manual = max(0, int(default_bytes or 0))
    try:
        mb = float(settings_db.get("download_speed_limit", 0))
        if mb >= 0:
            manual = int(mb * 1048576)
    except (ValueError, TypeError):
        pass
    with _active_streams_lock:
        streams = max(1, _active_throttled_streams)
    pressure, adaptive = 0.0, 0
    if resource_prot:
        pressure = cpu_monitor.get_throttle_pressure(cpu_threshold)
        if pressure >= 0.05:
            adaptive = int((80 * 1048576) * ((2.0 / 80.0) ** (pressure ** 1.4)))
            if manual > 0:
                adaptive = min(adaptive, max(262144, int(manual * max(0.10, 1.0 - 0.90 * pressure))))
    eff = min(manual, adaptive) if (manual > 0 and adaptive > 0) else (manual or adaptive)
    return (max(65536, eff // streams) if eff > 0 else 0), pressure, streams


_guard_status_lock = threading.Lock()
_guard_status = {"ts": 0.0, "pressure": 0.0, "cap_bps": 0, "streams": 1}


def get_speed_limit_status() -> dict:
    try:
        manual_mb = max(0.0, float(settings_db.get("download_speed_limit", 0) or 0))
    except (ValueError, TypeError):
        manual_mb = 0.0
    resource_prot = bool(settings_db.get("system_resource_protection", True))
    now = time.time()
    with _guard_status_lock:
        ts = float(_guard_status["ts"])
        pressure = float(_guard_status["pressure"])
        cap_bps = int(_guard_status["cap_bps"])
        streams = int(_guard_status["streams"])
    adaptive_active = resource_prot and (now - ts) <= 10.0 and pressure >= 0.05 and cap_bps > 0
    adaptive_mb = round(cap_bps / 1048576.0, 1) if adaptive_active else 0.0
    if manual_mb > 0 and adaptive_active:
        eff_mb = min(manual_mb, adaptive_mb)
        mode = "both" if adaptive_mb < (manual_mb - 0.05) else "manual"
    elif adaptive_active:
        eff_mb = adaptive_mb
        mode = "adaptive"
    elif manual_mb > 0:
        eff_mb = manual_mb
        mode = "manual"
    else:
        eff_mb = 0.0
        mode = "none"
    return {
        "limited": mode != "none",
        "mode": mode,
        "manual_mb": round(manual_mb, 2),
        "adaptive_active": adaptive_active,
        "adaptive_mb": adaptive_mb,
        "effective_mb": round(eff_mb, 2),
        "pressure": round(pressure, 2) if adaptive_active else 0.0,
        "streams": streams if adaptive_active else 0,
    }


def pace_transfer_chunk(buf_len: int, chunk_start: float, default_limit_bytes: int, resource_prot: bool, cpu_threshold: float) -> float:
    lim, p, streams = _effective_speed_limit_bytes(default_limit_bytes, resource_prot, cpu_threshold)
    total_cap = lim * streams if lim > 0 else 0
    with _guard_status_lock:
        _guard_status["ts"] = time.time()
        _guard_status["pressure"] = float(p) if resource_prot else 0.0
        _guard_status["cap_bps"] = int(total_cap) if (resource_prot and p >= 0.05) else 0
        _guard_status["streams"] = int(streams)
    if resource_prot:
        cpu_monitor.maybe_log_state(p, total_cap, streams)
    if lim > 0 and buf_len > 0:
        wait_s = (buf_len / lim) - (time.time() - chunk_start)
        if wait_s > 0:
            time.sleep(min(1.0, wait_s))
    return p


def _live_speed_limit_bytes(default_bytes: int = 0) -> int:
    total_limit = max(0, int(default_bytes or 0))
    try:
        mb = float(settings_db.get("download_speed_limit", 0))
        if mb >= 0:
            total_limit = int(mb * 1024 * 1024)
    except (ValueError, TypeError):
        pass
    if total_limit <= 0:
        return 0
    with _active_streams_lock:
        streams = max(1, _active_throttled_streams)
    return max(65536, total_limit // streams)


def copy_chunked_with_limit(
    src: Path,
    dst: Path,
    speed_limit_bytes: int = 0,
    progress_callback: Optional[Callable[[int, int, float], None]] = None,
    total_expected: int = 0,
    already_copied: int = 0,
    timing_out: Optional[List[float]] = None,
) -> int:
    """
    Copie src vers dst par blocs (chunks) avec limitation de vitesse,
    protection des ressources système (fadvise, chunk 1MB, régulation CPU) et callback de progression.
    Retourne le nombre d'octets copiés pour ce fichier.
    """
    chunk_size = 1024 * 1024  # 1 Mo (réduit les appels système CPU de 75 % par rapport à 256 Ko)
    resource_prot = settings_db.get("system_resource_protection", True)
    raw_thresh = settings_db.get("throttle_cpu_threshold", 0)
    try:
        cfg_thresh = int(raw_thresh)
    except (ValueError, TypeError):
        cfg_thresh = 0
    cpu_threshold = float(cfg_thresh if cfg_thresh > 0 else get_auto_cpu_threshold())
    bytes_since_evict = 0
    bytes_since_sync = 0
    last_pressure = 0.0
    copied = 0
    t_start = time.time()
    t_first_byte: Optional[float] = None
    last_callback_time = t_start
    last_callback_bytes = 0

    with _throttled_stream_slot(), open(src, "rb") as fsrc, open(dst, "wb") as fdst:
        if resource_prot:
            apply_io_cpu_optimizations(fsrc.fileno(), fdst.fileno())

        while True:
            chunk_start = time.time()
            buf = fsrc.read(chunk_size)
            if not buf:
                break
            if t_first_byte is None:
                t_first_byte = time.time()
                last_callback_time = t_first_byte
            fdst.write(buf)
            buf_len = len(buf)
            copied += buf_len

            # Libération immédiate de la mémoire tampon (Page Cache) pour éviter l'explosion de RAM
            if resource_prot:
                bytes_since_evict += buf_len
                if bytes_since_evict >= 4 * 1024 * 1024:  # Tous les 4 Mo
                    bytes_since_sync += bytes_since_evict
                    if (last_pressure >= 0.25 and bytes_since_sync >= 16 * 1048576) or bytes_since_sync >= 32 * 1048576:
                        try:
                            fdst.flush()
                            if hasattr(os, "fdatasync"):
                                os.fdatasync(fdst.fileno())
                        except Exception:
                            pass
                        bytes_since_sync = 0
                    if hasattr(os, "posix_fadvise"):
                        try:
                            os.posix_fadvise(fdst.fileno(), max(0, copied - bytes_since_evict), bytes_since_evict, os.POSIX_FADV_DONTNEED)
                            os.posix_fadvise(fsrc.fileno(), max(0, copied - bytes_since_evict), bytes_since_evict, os.POSIX_FADV_DONTNEED)
                        except Exception:
                            pass
                    bytes_since_evict = 0

            last_pressure = pace_transfer_chunk(buf_len, chunk_start, speed_limit_bytes, resource_prot, _configured_cpu_threshold())

            # Notification de progression périodique (toutes les 0.5s)
            now = time.time()
            if progress_callback and (now - last_callback_time >= 0.5):
                interval_bytes = copied - last_callback_bytes
                interval_time = max(0.001, now - last_callback_time)
                instant_speed = interval_bytes / interval_time
                progress_callback(already_copied + copied, total_expected, instant_speed)
                last_callback_time = now
                last_callback_bytes = copied

        if resource_prot and hasattr(os, "posix_fadvise"):
            try:
                os.posix_fadvise(fdst.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
                os.posix_fadvise(fsrc.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
            except Exception:
                pass

    t_copy_end = time.time()
    effective_start = t_first_byte if t_first_byte is not None else t_start
    if timing_out is not None:
        timing_out.append(max(0.001, t_copy_end - effective_start))

    if progress_callback:
        total_time = max(0.001, t_copy_end - effective_start)
        instant_speed = copied / total_time
        progress_callback(already_copied + copied, total_expected, instant_speed)

    return copied


def _collect_from_folder(
    folder: Path, allowed_exts: set, expected_set: set, ignored_exts: Optional[set] = None
) -> List[Path]:
    if ignored_exts is None:
        ignored_exts = get_ignored_exts()
    found: List[Path] = []
    for root, _, files in os.walk(folder):
        for f in files:
            p = Path(root) / f
            sfx = p.suffix.lower()
            if sfx in ignored_exts:
                continue
            if sfx in allowed_exts or f in expected_set:
                found.append(p)
    return found


def find_mounted_files(
    magnet_name: str,
    expected_files: List[str],
    ad_id: Optional[int] = None,
) -> List[Path]:
    mount_dir = Path(settings_db["rclone_mount_dir"])
    allowed_exts = get_allowed_exts()
    ignored_exts = get_ignored_exts()
    expected_set = {
        Path(f).name
        for f in expected_files
        if f and Path(f).suffix.lower() not in ignored_exts
    }
    stem_name = Path(magnet_name).stem
    sim_target = simplify_name(magnet_name)

    # Candidats directs avec ad_id si AllDebrid a suffixé le dossier (ex: "<nom> (<ad_id>)")
    id_candidates: List[Path] = []
    if ad_id:
        id_candidates.extend([
            mount_dir / f"{magnet_name} ({ad_id})",
            mount_dir / f"{stem_name} ({ad_id})",
        ])
        for cand in id_candidates:
            try:
                if cand.is_file():
                    if cand.suffix.lower() not in ignored_exts:
                        return [cand]
                    continue
                if cand.is_dir():
                    matched = _collect_from_folder(cand, allowed_exts, expected_set, ignored_exts)
                    if matched:
                        return matched
            except OSError:
                continue

    # 1. Forcer un readdir sur la racine pour invalider les caches négatifs FUSE
    target_lowers = {magnet_name.lower(), stem_name.lower()}
    if ad_id:
        target_lowers.add(f"{magnet_name.lower()} ({ad_id})")
        target_lowers.add(f"{stem_name.lower()} ({ad_id})")

    try:
        with os.scandir(mount_dir) as it:
            for entry in it:
                entry_sim = simplify_name(entry.name)
                if entry.name.lower() in target_lowers or (sim_target and entry_sim == sim_target):
                    p = Path(entry.path)
                    try:
                        if entry.is_file():
                            if p.suffix.lower() not in ignored_exts:
                                return [p]
                            continue
                        if entry.is_dir():
                            matched = _collect_from_folder(p, allowed_exts, expected_set, ignored_exts)
                            if matched:
                                return matched
                    except OSError:
                        continue
    except OSError:
        pass

    # 2. Accès direct forcé par listdir() / stat() sur les chemins probables
    for cand in [mount_dir / magnet_name, mount_dir / stem_name] + id_candidates:
        try:
            if cand.is_file():
                if cand.suffix.lower() not in ignored_exts:
                    return [cand]
                continue
            os.listdir(cand)
            matched = _collect_from_folder(cand, allowed_exts, expected_set, ignored_exts)
            if matched:
                return matched
        except OSError:
            continue

    # 3. Test direct <dossier_candidat>/<fichier_attendu> ou sous-chemin attendu
    candidates = [mount_dir, mount_dir / magnet_name, mount_dir / stem_name] + id_candidates
    for exp_raw in expected_files:
        if not exp_raw:
            continue
        exp_path = Path(exp_raw)
        if exp_path.suffix.lower() in ignored_exts:
            continue
        for base_cand in candidates:
            for test_target in [base_cand / exp_path, base_cand / exp_path.name]:
                try:
                    if test_target.is_file():
                        if base_cand != mount_dir and base_cand.is_dir():
                            matched = _collect_from_folder(base_cand, allowed_exts, expected_set, ignored_exts)
                            if matched:
                                return matched
                        if test_target.suffix.lower() not in ignored_exts:
                            return [test_target]
                except OSError:
                    continue

    return []


def plan_torrent_destinations(
    entry: Dict[str, Any],
    source_files: List[Path],
    dest_dir: Path,
) -> Tuple[Path, List[Tuple[Path, Path]]]:
    """
    Calcule le dossier racine et les paires (source, destination) pour un torrent,
    en évitant les collisions de dossiers (_1, _2, ...) pour les dossiers multi-fichiers.
    """
    subfolder_mode = (entry.get("subfolder_mode") or "none").strip().lower()
    custom_subfolder = (entry.get("custom_subfolder") or entry.get("subfolder") or "").strip()
    clean_root_name = sanitize_filename(entry["name"])

    if entry.get("subfolder_resolved"):
        target_dir = dest_dir
    elif subfolder_mode == "auto":
        sub_name = get_subfolder_name(entry["name"])
        target_dir = dest_dir if dest_dir.name == sub_name else (dest_dir / sub_name)
    elif subfolder_mode == "manual":
        clean_sub = sanitize_filename(custom_subfolder) or get_subfolder_name(entry["name"])
        target_dir = dest_dir if dest_dir.name == clean_sub else (dest_dir / clean_sub)
    else:
        target_dir = dest_dir

    if subfolder_mode in ("auto", "manual") or len(source_files) <= 1:
        root_path = target_dir
        pairs = [(src, target_dir / src.name) for src in source_files]
        return root_path, pairs

    if entry.get("target_folder"):
        release_dir = Path(str(entry["target_folder"]))
    else:
        release_dir = ensure_unique_target_dir(
            target_dir / clean_root_name,
            exclude_hash=entry.get("hash"),
        )
    return release_dir, [(src, release_dir / src.name) for src in source_files]


def materialize_files_for_torrent(
    entry: Dict[str, Any],
    source_files: List[Path],
    mode: str,
    dest_dir: Path,
    speed_limit_bytes: int = 0,
    progress_callback: Optional[Callable[[int, int, float], None]] = None,
) -> Tuple[str, List[str], int, float]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    ignored_exts = get_ignored_exts()
    source_files = [f for f in source_files if f.suffix.lower() not in ignored_exts]
    if not source_files:
        return str(dest_dir), [], 0, 0.0

    created_paths: List[str] = []
    skipped_paths: List[str] = []
    total_copied_bytes = 0
    t_transfer_start = time.time()
    copy_durations: List[float] = []
    info_h = str(entry.get("hash") or "")[:8]
    conflict_action = str(entry.get("conflict_action") or "").strip().lower()

    total_expected_bytes = int(entry.get("size") or sum(f.stat().st_size for f in source_files if f.exists()))
    root_path, planned_pairs = plan_torrent_destinations(entry, source_files, dest_dir)
    root_path.mkdir(parents=True, exist_ok=True)

    def _transfer(src: Path, dst: Path, already_copied: int) -> int:
        dst.parent.mkdir(parents=True, exist_ok=True)
        # Si aucune action explicite n'est demandée et que le fichier de destination a la même taille, on le réutilise
        if not conflict_action and mode == "download" and dst.exists() and not dst.is_symlink():
            try:
                src_sz = src.stat().st_size
                if dst.stat().st_size == src_sz:
                    if progress_callback:
                        progress_callback(already_copied + src_sz, total_expected_bytes, 0.0)
                    return src_sz
            except OSError:
                pass

        if dst.exists() or dst.is_symlink():
            try:
                dst.unlink()
            except OSError:
                pass

        if mode == "download":
            part_name = f".{dst.name}.{info_h}.part" if info_h else f".{dst.name}.part"
            tmp_dst = dst.with_name(part_name)
            if tmp_dst.exists():
                try:
                    tmp_dst.unlink()
                except OSError:
                    pass
            bytes_copied = copy_chunked_with_limit(
                src,
                tmp_dst,
                speed_limit_bytes=speed_limit_bytes,
                progress_callback=progress_callback,
                total_expected=total_expected_bytes,
                already_copied=already_copied,
                timing_out=copy_durations,
            )
            if tmp_dst.exists():
                os.replace(tmp_dst, dst)
            elif dst.exists() and dst.stat().st_size == src.stat().st_size:
                pass
            else:
                raise FileNotFoundError(f"Fichier temporaire disparu après copie : {tmp_dst}")
            return bytes_copied
        else:
            os.symlink(src, dst)
            return 0

    reserved_paths: set = set()
    for src, dst in planned_pairs:
        if dst.exists() or dst.is_symlink():
            if conflict_action == "skip":
                skipped_paths.append(str(dst))
                try:
                    if progress_callback and src.exists():
                        total_copied_bytes += src.stat().st_size
                        progress_callback(total_copied_bytes, total_expected_bytes, 0.0)
                except OSError:
                    pass
                continue
            elif conflict_action == "rename":
                dst = get_unique_file_path(dst, reserved=reserved_paths)
        reserved_paths.add(os.path.normpath(str(dst)))
        bytes_copied = _transfer(src, dst, total_copied_bytes)
        total_copied_bytes += bytes_copied
        created_paths.append(str(dst))

    duration = max(0.001, sum(copy_durations) if copy_durations else (time.time() - t_transfer_start))
    if len(planned_pairs) == 1:
        single_path = created_paths[0] if created_paths else (skipped_paths[0] if skipped_paths else str(planned_pairs[0][1]))
        return single_path, created_paths, total_copied_bytes, duration

    return str(root_path), created_paths, total_copied_bytes, duration


def remove_local_artifacts(item: Dict[str, Any]) -> None:
    for lp in item.get("linked_paths", []):
        try:
            p = Path(lp)
            if p.is_symlink() or p.is_file():
                p.unlink(missing_ok=True)
        except OSError:
            pass
    cpath = Path(item.get("content_path", ""))
    save_root = str(item.get("save_path") or settings_db["download_base_dir"])
    if cpath.is_symlink() or cpath.is_file():
        parent_dir = cpath.parent
        cpath.unlink(missing_ok=True)
        try:
            if parent_dir != Path(save_root) and str(parent_dir).startswith(save_root) and parent_dir.is_dir():
                if not any(parent_dir.iterdir()):
                    parent_dir.rmdir()
        except OSError:
            pass
    elif cpath.is_dir() and str(cpath).startswith(save_root) and str(cpath) != save_root:
        shutil.rmtree(cpath, ignore_errors=True)
    if (item.get("is_ad_folder") or item.get("is_mega")) and item.get("name"):
        clean_sub = sanitize_filename(str(item.get("name") or ""))
        if clean_sub:
            sub_dir = Path(save_root) / clean_sub
            if sub_dir.is_dir() and str(sub_dir).startswith(save_root) and str(sub_dir) != save_root:
                shutil.rmtree(sub_dir, ignore_errors=True)
    info_h = str(item.get("hash") or "")[:8]
    if info_h:
        candidate_dirs = {Path(save_root)}
        if str(cpath):
            candidate_dirs.add(cpath.parent)
        for d in candidate_dirs:
            try:
                if d.is_dir():
                    for part in d.glob(f".*.{info_h}.part"):
                        if part.is_file() or part.is_symlink():
                            part.unlink(missing_ok=True)
            except OSError:
                pass


def is_already_imported_by_arr(item: Dict[str, Any]) -> bool:
    linked_paths = item.get("linked_paths") or []
    if linked_paths:
        return all(not os.path.lexists(p) for p in linked_paths)
    cpath_str = item.get("content_path", "")
    if not cpath_str:
        return False
    cpath = Path(cpath_str)
    if not os.path.lexists(cpath):
        return True
    if cpath.is_dir():
        return len(list(cpath.iterdir())) == 0
    return False


def download_http_file_chunked(
    url: str,
    dst: Path,
    tmp_dst: Path,
    speed_limit_bytes: int = 0,
    total_expected: int = 0,
    progress_callback: Optional[Callable[[int, int, float], None]] = None,
) -> Tuple[int, float]:
    """
    Télécharge un fichier HTTP/HTTPS en streaming par blocs avec limitation de vitesse,
    protection des ressources système (fadvise, chunk 1MB, régulation CPU)
    et callback de progression vers un fichier temporaire tmp_dst avant renommage en dst.
    """
    chunk_size = 1024 * 1024  # 1 Mo (réduit les appels système CPU de 75 % par rapport à 256 Ko)
    resource_prot = settings_db.get("system_resource_protection", True)
    raw_thresh = settings_db.get("throttle_cpu_threshold", 0)
    try:
        cfg_thresh = int(raw_thresh)
    except (ValueError, TypeError):
        cfg_thresh = 0
    cpu_threshold = float(cfg_thresh if cfg_thresh > 0 else get_auto_cpu_threshold())
    bytes_since_evict = 0
    copied = 0
    t_start = time.time()
    t_first_byte: Optional[float] = None
    last_callback_time = t_start
    last_callback_bytes = 0
    stall_check_time = t_start
    stall_check_bytes = 0

    if tmp_dst.exists():
        tmp_dst.unlink()

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OmniSym",
    }

    http_timeout = httpx.Timeout(connect=20.0, read=25.0, write=25.0, pool=20.0)
    with _throttled_stream_slot(), httpx.Client(follow_redirects=True, timeout=http_timeout) as client:
        with client.stream("GET", url, headers=headers) as resp:
            resp.raise_for_status()
            content_len = resp.headers.get("content-length")
            if content_len and content_len.isdigit():
                exp = int(content_len)
                if exp > 0:
                    total_expected = exp

            with open(tmp_dst, "wb") as fdst:
                if resource_prot:
                    apply_io_cpu_optimizations(None, fdst.fileno())

                for chunk in resp.iter_bytes(chunk_size=chunk_size):
                    chunk_start = time.time()
                    if not chunk:
                        continue
                    if t_first_byte is None:
                        t_first_byte = time.time()
                        last_callback_time = t_first_byte
                    fdst.write(chunk)
                    buf_len = len(chunk)
                    copied += buf_len

                    # Libération immédiate de la mémoire tampon (Page Cache) pour éviter l'explosion de RAM
                    if resource_prot:
                        bytes_since_evict += buf_len
                        if bytes_since_evict >= 4 * 1024 * 1024:  # Tous les 4 Mo
                            if hasattr(os, "posix_fadvise"):
                                try:
                                    os.posix_fadvise(fdst.fileno(), max(0, copied - bytes_since_evict), bytes_since_evict, os.POSIX_FADV_DONTNEED)
                                except Exception:
                                    pass
                            bytes_since_evict = 0

                    # Limitation manuelle dynamique de vitesse si active
                    pace_transfer_chunk(buf_len, chunk_start, speed_limit_bytes, resource_prot, _configured_cpu_threshold())

                    now = time.time()
                    if now - stall_check_time >= 30.0:
                        delta_b = copied - stall_check_bytes
                        delta_t = now - stall_check_time
                        cur_limit = _live_speed_limit_bytes(speed_limit_bytes)
                        if (cur_limit == 0 or cur_limit >= 16384) and (delta_b / delta_t) < 4096:
                            raise TimeoutError("Débit nul / téléchargement bloqué depuis 30s")
                        stall_check_time = now
                        stall_check_bytes = copied

                    if progress_callback and (now - last_callback_time >= 0.5):
                        interval_bytes = copied - last_callback_bytes
                        interval_time = max(0.001, now - last_callback_time)
                        instant_speed = interval_bytes / interval_time
                        progress_callback(copied, total_expected, instant_speed)
                        last_callback_time = now
                        last_callback_bytes = copied

                if resource_prot and hasattr(os, "posix_fadvise"):
                    try:
                        os.posix_fadvise(fdst.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
                    except Exception:
                        pass

    t_dl_end = time.time()
    effective_start = t_first_byte if t_first_byte is not None else t_start

    if progress_callback:
        total_time = max(0.001, t_dl_end - effective_start)
        instant_speed = copied / total_time
        progress_callback(copied, total_expected, instant_speed)

    if dst.exists() or dst.is_symlink():
        dst.unlink()
    os.replace(tmp_dst, dst)
    duration = max(0.001, t_dl_end - effective_start)
    return copied, duration


def _resolve_existing_path(raw_path: str) -> Optional[Path]:
    """Remonte l'arborescence jusqu'au premier dossier existant afin de mesurer l'espace disque réel."""
    if not raw_path:
        return None
    try:
        cur = Path(raw_path)
        while not cur.exists() and cur != cur.parent:
            cur = cur.parent
        return cur if cur.exists() else None
    except Exception:
        return None


def _is_rclone_mount(resolved: Path, rclone_mount_dir: str) -> bool:
    """Vérifie si un chemin correspond à un montage rclone/cloud (à exclure de la surveillance disque)."""
    try:
        resolved_real = resolved.resolve()
    except Exception:
        resolved_real = resolved

    if rclone_mount_dir:
        try:
            rclone_resolved = _resolve_existing_path(rclone_mount_dir)
            if rclone_resolved is not None:
                rclone_real = rclone_resolved.resolve()
                if resolved_real == rclone_real or rclone_real in resolved_real.parents:
                    return True
                if os.stat(resolved_real).st_dev == os.stat(rclone_real).st_dev:
                    # Même st_dev que le montage rclone uniquement si différent de '/'
                    if resolved_real != Path("/"):
                        return True
        except Exception:
            pass

    proc_mounts = Path("/proc/mounts")
    if proc_mounts.is_file():
        try:
            target_str = str(resolved_real)
            best_len = -1
            best_fstype = ""
            with proc_mounts.open("r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    parts = line.split()
                    if len(parts) < 3:
                        continue
                    mnt_point = parts[1].replace("\\040", " ")
                    fstype = parts[2].lower()
                    if target_str == mnt_point or (
                        mnt_point == "/" or target_str.startswith(mnt_point.rstrip("/") + "/")
                    ):
                        if len(mnt_point) > best_len:
                            best_len = len(mnt_point)
                            best_fstype = fstype
            if best_fstype in ("fuse.rclone", "rclone"):
                return True
        except Exception:
            pass
    return False


def get_disk_usage_info(threshold_gb: Optional[float] = None) -> Dict[str, Any]:
    """
    Mesure l'espace disque libre et utilisé sur les volumes de stockage utilisés par OmniSym
    (dossier DL principal, dossier DDL, données/état, services à chemin absolu et dossiers de médiathèque),
    dédupliqués par système de fichiers et en excluant les montages rclone/cloud.
    """
    if threshold_gb is None:
        raw_thresh = settings_db.get("disk_free_threshold_gb", 20.0)
        try:
            eff_threshold = max(0.0, float(raw_thresh if raw_thresh is not None else 20.0))
        except (ValueError, TypeError):
            eff_threshold = 20.0
    else:
        eff_threshold = max(0.0, float(threshold_gb))

    dl_dir = str(settings_db.get("download_base_dir") or "/mnt/virtual/Medias/DL").strip()
    ddl_dir = str(settings_db.get("ddl_download_dir") or "/mnt/virtual/Medias/DL/DDL").strip()
    data_dir = str(STATE_FILE.parent)
    rclone_dir = str(settings_db.get("rclone_mount_dir") or "").strip()

    candidates: List[Tuple[str, str, str]] = [
        ("download_base", "Dossier Téléchargements (DL)", dl_dir),
        ("ddl_dir", "Dossier DDL", ddl_dir),
        ("data_dir", "Données & Cache OmniSym", data_dir),
    ]

    services_cfg = settings_db.get("services") or {}
    if isinstance(services_cfg, dict):
        for svc_cfg in services_cfg.values():
            if isinstance(svc_cfg, dict):
                subp = str(svc_cfg.get("subpath") or "").strip()
                if subp.startswith("/"):
                    candidates.append(("service_path", "Dossier Service (*arr)", subp))

    media_paths_raw = str(settings_db.get("media_scan_paths") or "")
    for mp in media_paths_raw.split(","):
        mp_clean = mp.strip()
        if mp_clean:
            candidates.append(("media_path", "Médiathèque", mp_clean))

    volumes: List[Dict[str, Any]] = []
    seen_devs: Dict[int, Dict[str, Any]] = {}
    gib = 1024 ** 3

    for role, label, raw_p in candidates:
        if not raw_p:
            continue
        resolved = _resolve_existing_path(raw_p)
        if resolved is None:
            continue
        if _is_rclone_mount(resolved, rclone_dir):
            continue
        try:
            st = os.stat(resolved)
            dev_id = int(st.st_dev)
            if dev_id in seen_devs:
                existing = seen_devs[dev_id]
                if role not in existing["roles"]:
                    existing["roles"].append(role)
                # Conserver une liste concise de chemins pour éviter le bruit sur un pool partagé
                if role != "media_path" or "media_path" in existing["roles"][:1]:
                    if raw_p not in existing["paths"]:
                        existing["paths"].append(raw_p)
                continue

            usage = shutil.disk_usage(resolved)
            total_b = int(usage.total)
            used_b = int(usage.used)
            free_b = int(usage.free)
            free_gb = round(free_b / gib, 2)
            used_gb = round(used_b / gib, 2)
            total_gb = round(total_b / gib, 2)
            used_pct = round((used_b / total_b) * 100.0, 1) if total_b > 0 else 0.0
            is_low = eff_threshold > 0 and free_gb < eff_threshold
            is_near = eff_threshold > 0 and not is_low and free_gb < (eff_threshold * 1.25)

            entry = {
                "id": f"{role}:{dev_id}",
                "dev": dev_id,
                "role": role,
                "roles": [role],
                "label": label,
                "path": raw_p,
                "resolved_path": str(resolved),
                "paths": [raw_p],
                "total_bytes": total_b,
                "used_bytes": used_b,
                "free_bytes": free_b,
                "total_gb": total_gb,
                "used_gb": used_gb,
                "free_gb": free_gb,
                "used_pct": used_pct,
                "low_space": is_low,
                "near_threshold": is_near,
            }
            seen_devs[dev_id] = entry
            volumes.append(entry)
        except Exception as exc:
            logger.debug(f"Storage: impossible de lire l'espace disque pour '{raw_p}': {exc}")

    alerts = [v for v in volumes if v.get("low_space")]
    return {
        "threshold_gb": eff_threshold,
        "volumes": volumes,
        "alerts": alerts,
        "has_alert": len(alerts) > 0,
        "checked_at": int(time.time()),
    }
