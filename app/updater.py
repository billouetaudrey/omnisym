"""Gestionnaire de vérification et de mise à jour applicative pour OmniSym.

Supporte tous les environnements :
- Bare-Metal (Linux systemd / start.sh, Windows, macOS) via git pull ou archive ZIP GitHub
- Docker (avec montage RW pour mise à jour en 1 clic, ou détection :ro avec commande hôte)
"""

import asyncio
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.config import APP_VERSION, GITHUB_URL, logger

APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent

_UPDATE_CHECK_TTL = 3600  # 1 heure de cache entre vérifications automatiques
_update_lock = asyncio.Lock()
_check_cache: Dict[str, Any] = {
    "ts": 0.0,
    "latest_version": None,
    "changelog_fr": "",
    "changelog_en": "",
    "error": None,
}


def _get_repo_slug() -> str:
    """Extrait 'owner/repo' depuis GITHUB_URL."""
    cleaned = GITHUB_URL.rstrip("/")
    m = re.search(r"github\.com/([^/]+/[^/]+?)(?:\.git)?$", cleaned)
    return m.group(1) if m else "billouetaudrey/omnisym"


def parse_version(ver: str) -> Tuple[int, ...]:
    """Convertit une chaîne SemVer ('2.19.10') en tuple d'entiers comparable."""
    nums = [int(x) for x in re.findall(r"\d+", str(ver or ""))]
    return tuple(nums) if nums else (0,)


def _is_path_writable(p: Path) -> bool:
    """Vérifie réellement si un fichier ou dossier est accessible en écriture (détecte :ro)."""
    if not p.exists():
        return False
    try:
        if hasattr(os, "statvfs") and hasattr(os, "ST_RDONLY"):
            st = os.statvfs(p)
            if st.f_flag & os.ST_RDONLY:
                return False
        if p.is_dir():
            probe = p / f".omnisym_write_probe_{os.getpid()}"
            probe.write_text("", encoding="utf-8")
            probe.unlink()
        else:
            with open(p, "rb+"):
                pass
        return True
    except OSError:
        return False


def detect_environment() -> Dict[str, Any]:
    """Détecte le mode d'installation et la capacité d'auto-mise à jour."""
    is_docker = Path("/.dockerenv").exists() or bool(os.getenv("container"))
    if not is_docker:
        cgroup = Path("/proc/1/cgroup")
        if cgroup.is_file():
            try:
                txt = cgroup.read_text(encoding="utf-8", errors="ignore")
                if "docker" in txt or "containerd" in txt or "kubepods" in txt:
                    is_docker = True
            except OSError:
                pass

    is_systemd = bool(os.getenv("INVOCATION_ID"))
    has_git_dir = (PROJECT_ROOT / ".git").exists()
    has_git_bin = shutil.which("git") is not None
    has_git = has_git_dir and has_git_bin

    app_writable = _is_path_writable(APP_DIR)
    app_py_path = PROJECT_ROOT / "app.py"
    req_path = PROJECT_ROOT / "requirements.txt"
    app_py_writable = _is_path_writable(app_py_path) if app_py_path.exists() else app_writable
    req_writable = _is_path_writable(req_path) if req_path.exists() else app_writable

    can_self_update = bool(app_writable and app_py_writable and req_writable)

    if is_docker:
        install_mode = "docker_rw" if can_self_update else "docker_ro"
    elif can_self_update:
        install_mode = "bare_metal_git" if has_git else "bare_metal_zip"
    else:
        install_mode = "readonly"

    update_method = "none"
    if can_self_update:
        update_method = "git" if has_git else "zip"

    return {
        "is_docker": is_docker,
        "is_systemd": is_systemd,
        "has_git": has_git,
        "can_self_update": can_self_update,
        "install_mode": install_mode,
        "update_method": update_method,
    }


def _extract_changelog_section(markdown_text: str, version: str) -> str:
    """Extrait les notes de version pour `version` depuis CHANGELOG(.fr).md."""
    if not markdown_text or not version:
        return ""
    pattern = re.compile(
        rf"^##\s+\[?v?{re.escape(version)}\]?[^\n]*\n(.*?)(?=^##\s+\[|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    m = pattern.search(markdown_text)
    if m:
        return m.group(1).strip()
    # Repli : retourner la première section ## [...] si la version exacte n'y figure pas encore
    m_first = re.search(r"^##\s+\[?v?([^\n\]]+)\]?[^\n]*\n(.*?)(?=^##\s+\[|\Z)", markdown_text, re.MULTILINE | re.DOTALL)
    return m_first.group(2).strip() if m_first else ""


async def check_for_updates(force: bool = False, lang: str = "fr") -> Dict[str, Any]:
    """Vérifie la dernière version disponible sur GitHub (avec cache 1h)."""
    env = detect_environment()
    repo = _get_repo_slug()
    now = time.time()

    need_fetch = force or (_check_cache["latest_version"] is None) or (now - _check_cache["ts"] > _UPDATE_CHECK_TTL)

    if need_fetch:
        headers = {"Cache-Control": "no-cache", "User-Agent": f"OmniSym/{APP_VERSION}"}
        try:
            async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
                cfg_url = f"https://raw.githubusercontent.com/{repo}/main/app/config.py"
                resp = await client.get(cfg_url, headers=headers)
                if resp.status_code != 200:
                    raise RuntimeError(f"HTTP {resp.status_code}")
                m_ver = re.search(r'APP_VERSION\s*=\s*["\']([^"\']+)["\']', resp.text)
                if not m_ver:
                    raise RuntimeError("APP_VERSION introuvable dans config.py distant")

                latest_ver = m_ver.group(1).strip()
                cl_fr = ""
                cl_en = ""

                if parse_version(latest_ver) > parse_version(APP_VERSION):
                    for fn, key in (("CHANGELOG.fr.md", "fr"), ("CHANGELOG.md", "en")):
                        try:
                            cl_resp = await client.get(f"https://raw.githubusercontent.com/{repo}/main/{fn}", headers=headers)
                            if cl_resp.status_code == 200:
                                sec = _extract_changelog_section(cl_resp.text, latest_ver)
                                if key == "fr":
                                    cl_fr = sec
                                else:
                                    cl_en = sec
                        except Exception:
                            pass

                _check_cache.update(
                    {
                        "ts": now,
                        "latest_version": latest_ver,
                        "changelog_fr": cl_fr,
                        "changelog_en": cl_en,
                        "error": None,
                    }
                )
        except Exception as exc:
            logger.debug(f"Updater: impossible de vérifier les mises à jour : {exc}")
            _check_cache["error"] = str(exc)
            if _check_cache["latest_version"] is None:
                return {
                    "ok": False,
                    "error": str(exc),
                    "current_version": APP_VERSION,
                    "latest_version": APP_VERSION,
                    "update_available": False,
                    "changelog": "",
                    "github_url": GITHUB_URL,
                    "changelog_url": f"{GITHUB_URL}/blob/main/{'CHANGELOG.fr.md' if lang == 'fr' else 'CHANGELOG.md'}",
                    "env": env,
                    "checked_at": int(now),
                }

    latest = _check_cache["latest_version"] or APP_VERSION
    update_available = parse_version(latest) > parse_version(APP_VERSION)
    changelog = (_check_cache["changelog_fr"] or _check_cache["changelog_en"]) if lang == "fr" else (_check_cache["changelog_en"] or _check_cache["changelog_fr"])

    return {
        "ok": _check_cache["error"] is None,
        "error": _check_cache["error"],
        "current_version": APP_VERSION,
        "latest_version": latest,
        "update_available": update_available,
        "changelog": changelog,
        "github_url": GITHUB_URL,
        "changelog_url": f"{GITHUB_URL}/blob/main/{'CHANGELOG.fr.md' if lang == 'fr' else 'CHANGELOG.md'}",
        "env": env,
        "checked_at": int(_check_cache["ts"] or now),
    }


def _apply_ownership(path: Path, uid: int, gid: int) -> None:
    """Préserve le propriétaire d'origine si exécuté en tant que root (ex: Docker PUID/PGID)."""
    if hasattr(os, "geteuid") and os.geteuid() == 0 and hasattr(os, "chown"):
        try:
            os.chown(path, uid, gid)
        except OSError:
            pass


def _sync_directory(src_dir: Path, dst_dir: Path, uid: int, gid: int) -> None:
    """Synchronise `src_dir` vers `dst_dir` tout en préservant `__pycache__` et permissions."""
    dst_dir.mkdir(parents=True, exist_ok=True)
    _apply_ownership(dst_dir, uid, gid)

    expected_rel_paths = set()
    for item in src_dir.rglob("*"):
        rel = item.relative_to(src_dir)
        if "__pycache__" in rel.parts:
            continue
        expected_rel_paths.add(rel)
        target = dst_dir / rel
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            _apply_ownership(target, uid, gid)
        elif item.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
            _apply_ownership(target, uid, gid)

    # Nettoyer les anciens fichiers supprimés dans la nouvelle version
    for existing in sorted(dst_dir.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        rel = existing.relative_to(dst_dir)
        if "__pycache__" in rel.parts or existing.name.endswith(".pyc"):
            continue
        if rel not in expected_rel_paths:
            try:
                if existing.is_file() or existing.is_symlink():
                    existing.unlink()
                elif existing.is_dir() and not any(existing.iterdir()):
                    existing.rmdir()
            except OSError:
                pass


def _git_pull_sync() -> Tuple[bool, str]:
    """Met à jour le dépôt local via git pull --ff-only."""
    status_proc = subprocess.run(
        ["git", "-C", str(PROJECT_ROOT), "status", "--porcelain", "--untracked-files=no"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    if status_proc.returncode != 0:
        return False, status_proc.stderr.strip() or "git status error"
    if status_proc.stdout.strip():
        return False, "Modifications locales non validées détectées dans le dépôt Git. Utilisez 'git pull' manuellement."

    pull_proc = subprocess.run(
        ["git", "-C", str(PROJECT_ROOT), "pull", "--ff-only", "origin", "main"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if pull_proc.returncode != 0:
        err = pull_proc.stderr.strip() or pull_proc.stdout.strip() or "git pull failed"
        return False, err
    return True, pull_proc.stdout.strip()


def _install_zip_sync(zip_bytes: bytes) -> Tuple[bool, str]:
    """Extrait l'archive GitHub main.zip et remplace proprement les fichiers applicatifs."""
    try:
        st = APP_DIR.stat()
        uid, gid = st.st_uid, st.st_gid
    except OSError:
        uid, gid = -1, -1

    with tempfile.TemporaryDirectory(prefix="omnisym_upd_") as tmpdir:
        tmp_path = Path(tmpdir)
        zip_path = tmp_path / "update.zip"
        zip_path.write_bytes(zip_bytes)

        extract_dir = tmp_path / "extracted"
        extract_dir.mkdir()
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.infolist():
                member_path = (extract_dir / member.filename).resolve()
                if not str(member_path).startswith(str(extract_dir.resolve())):
                    return False, "Archive invalide (path traversal détecté)"
            zf.extractall(extract_dir)

        subdirs = [d for d in extract_dir.iterdir() if d.is_dir()]
        if not subdirs:
            return False, "Archive ZIP vide ou structure invalide"
        src_root = subdirs[0]

        if not (src_root / "app" / "config.py").is_file() or not (src_root / "app.py").is_file():
            return False, "Structure applicative manquante dans l'archive téléchargée"

        # Remplacement de app.py et requirements.txt
        for fname in ("app.py", "requirements.txt"):
            src_f = src_root / fname
            dst_f = PROJECT_ROOT / fname
            if src_f.is_file():
                shutil.copy2(src_f, dst_f)
                if uid >= 0:
                    _apply_ownership(dst_f, uid, gid)

        # Synchronisation de app/
        _sync_directory(src_root / "app", APP_DIR, uid, gid)

        # Mise à jour des docs/scripts optionnels uniquement s'ils existent déjà et sont modifiables
        for opt_name in ("CHANGELOG.md", "CHANGELOG.fr.md", "README.md", "README.fr.md", "install.sh", "start.sh"):
            src_opt = src_root / opt_name
            dst_opt = PROJECT_ROOT / opt_name
            if src_opt.is_file() and dst_opt.exists() and _is_path_writable(dst_opt):
                shutil.copy2(src_opt, dst_opt)
                if uid >= 0:
                    _apply_ownership(dst_opt, uid, gid)

    return True, "Archive extraite avec succès"


def _pip_install_sync() -> Tuple[bool, str]:
    """Met à jour les dépendances Python depuis requirements.txt."""
    req_file = PROJECT_ROOT / "requirements.txt"
    if not req_file.is_file():
        return True, ""

    cmd: List[str] = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--no-cache-dir",
        "--disable-pip-version-check",
        "-r",
        str(req_file),
    ]
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        cmd.insert(4, "--root-user-action=ignore")

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if proc.returncode != 0:
        return False, proc.stderr.strip() or proc.stdout.strip() or "pip install failed"
    return True, proc.stdout.strip()


def _build_detached_restart_cmd() -> List[str]:
    """Construit la commande de relance autonome pour exécution manuelle hors systemd/Docker."""
    argv = list(sys.argv)
    if argv and Path(argv[0]).name == "app.py":
        launch = [sys.executable, str(PROJECT_ROOT / "app.py"), *argv[1:]]
    else:
        uv_args = argv[1:] if len(argv) > 1 else ["app.main:app", "--host", "0.0.0.0", "--port", "6505"]
        launch = [sys.executable, "-m", "uvicorn", *uv_args]

    helper_code = (
        "import os, subprocess, sys, time; "
        "time.sleep(1.5); "
        f"subprocess.Popen({launch!r}, cwd={str(PROJECT_ROOT)!r}, start_new_session=True)"
    )
    return [sys.executable, "-c", helper_code]


async def schedule_restart(delay: float = 0.8) -> None:
    """Programme un redémarrage propre après envoi de la réponse HTTP."""
    env = detect_environment()

    async def _do_restart():
        await asyncio.sleep(delay)
        logger.info(f"Updater: redémarrage d'OmniSym (mode={env['install_mode']})...")
        if not env["is_docker"] and not env["is_systemd"]:
            try:
                cmd = _build_detached_restart_cmd()
                subprocess.Popen(
                    cmd,
                    cwd=str(PROJECT_ROOT),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
            except Exception as exc:
                logger.error(f"Updater: échec lancement du processus de redémarrage : {exc}")
                return

        # Docker (restart: unless-stopped) et systemd (Restart=always) relanceront automatiquement
        try:
            os.kill(os.getpid(), signal.SIGTERM)
        except Exception:
            os._exit(0)

    asyncio.create_task(_do_restart(), name="OmniSym-SelfRestart")


async def perform_update() -> Dict[str, Any]:
    """Télécharge et installe la mise à jour puis déclenche un redémarrage propre."""
    if _update_lock.locked():
        return {"ok": False, "error": "Une mise à jour est déjà en cours."}

    async with _update_lock:
        env = detect_environment()
        if not env["can_self_update"]:
            return {
                "ok": False,
                "code": "read_only",
                "error": "Les fichiers applicatifs sont montés en lecture seule (:ro).",
                "env": env,
            }

        status = await check_for_updates(force=True)
        latest = status.get("latest_version") or APP_VERSION
        if not status.get("update_available"):
            return {
                "ok": True,
                "already_up_to_date": True,
                "current_version": APP_VERSION,
                "latest_version": latest,
                "restarting": False,
                "env": env,
            }

        if env["update_method"] == "git":
            ok, msg = await asyncio.to_thread(_git_pull_sync)
            if not ok:
                return {"ok": False, "code": "git_error", "error": msg, "env": env}
        else:
            repo = _get_repo_slug()
            zip_url = f"https://github.com/{repo}/archive/refs/heads/main.zip"
            try:
                async with httpx.AsyncClient(timeout=45.0, follow_redirects=True) as client:
                    resp = await client.get(zip_url, headers={"User-Agent": f"OmniSym/{APP_VERSION}"})
                    if resp.status_code != 200:
                        return {"ok": False, "code": "download_error", "error": f"HTTP {resp.status_code}", "env": env}
                    zip_bytes = resp.content
            except Exception as exc:
                return {"ok": False, "code": "download_error", "error": str(exc), "env": env}

            ok, msg = await asyncio.to_thread(_install_zip_sync, zip_bytes)
            if not ok:
                return {"ok": False, "code": "extract_error", "error": msg, "env": env}

        # Mise à jour des dépendances Python
        pip_ok, pip_msg = await asyncio.to_thread(_pip_install_sync)
        if not pip_ok:
            logger.warning(f"Updater: avertissement pip install : {pip_msg}")
            return {"ok": False, "code": "pip_error", "error": pip_msg, "env": env}

        _check_cache["ts"] = 0.0
        await schedule_restart(delay=0.8)
        return {
            "ok": True,
            "already_up_to_date": False,
            "previous_version": APP_VERSION,
            "updated_to": latest,
            "restarting": True,
            "env": env,
        }
