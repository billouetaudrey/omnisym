import asyncio
import base64
import hashlib
import secrets
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.config import APP_VERSION, logger
from app.notifications import run_telegram_listener
from app.routers import finder, qbittorrent, scanner, speedtest, wanted, web
from app.state import load_state, settings_db
from app.worker import background_worker


async def run_periodic_quick_scanner():
    """Exécute automatiquement un scan incrémental rapide de la médiathèque à intervalle réglable."""
    logger.info("Démarrage du planificateur de scan rapide automatique.")
    await asyncio.sleep(60)
    last_check_time = time.time()
    while True:
        try:
            await asyncio.sleep(30)
            from app.scanner import scanner_service

            raw_interval = settings_db.get("auto_scan_interval", 60)
            interval_minutes = max(0, int(raw_interval if raw_interval is not None else 60))
            if interval_minutes > 0:
                now = time.time()
                effective_last = max(last_check_time, float(getattr(scanner_service, "_last_scan_end", 0.0) or 0.0))
                if now - effective_last >= interval_minutes * 60:
                    last_check_time = now
                    if scanner_service.status != "scanning":
                        logger.info(
                            f"Scanner: lancement automatique du scan rapide (intervalle: {interval_minutes} min)..."
                        )
                        await scanner_service.start_scan(force=False, force_full=False)
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.warning(f"Scanner: erreur planificateur de scan rapide: {e}")
            await asyncio.sleep(60)


async def run_periodic_disk_monitor():
    """Surveille périodiquement l'espace disque libre et déclenche une alerte log/Telegram si le seuil est dépassé."""
    from app.notifications import notifier
    from app.storage import get_disk_usage_info

    logger.info("Démarrage du moniteur périodique d'espace disque.")
    await asyncio.sleep(20)
    last_alerted: dict[str, float] = {}
    last_threshold: float = -1.0
    cooldown_sec = 6 * 3600

    while True:
        try:
            info = await asyncio.to_thread(get_disk_usage_info)
            thresh = float(info.get("threshold_gb") or 0.0)
            if thresh != last_threshold:
                last_alerted.clear()
                last_threshold = thresh

            if thresh > 0:
                now = time.time()
                to_notify = []
                for vol in info.get("volumes") or []:
                    vol_key = str(vol.get("dev") or vol.get("path") or "")
                    free_gb = float(vol.get("free_gb") or 0.0)
                    if vol.get("low_space"):
                        prev = last_alerted.get(vol_key, 0.0)
                        if prev == 0.0 or (now - prev) >= cooldown_sec:
                            to_notify.append(vol)
                            last_alerted[vol_key] = now
                    elif free_gb >= thresh * 1.1:
                        last_alerted.pop(vol_key, None)

                if to_notify:
                    summary = ", ".join(
                        f"{v.get('path')} ({v.get('free_gb')} Go libres < {thresh:g} Go)" for v in to_notify
                    )
                    logger.warning(f"Alerte espace disque faible : {summary}")
                    await notifier.notify_disk_space_low(to_notify, thresh)
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.warning(f"Storage: erreur moniteur d'espace disque: {e}")
            await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(app_instance: FastAPI):
    t_boot = time.perf_counter()
    load_state()

    def _on_task_done(t: asyncio.Task):
        try:
            if not t.cancelled() and t.exception():
                logger.error(
                    f"Tâche asynchrone '{t.get_name()}' a échoué avec une exception : {t.exception()}",
                    exc_info=t.exception(),
                )
        except Exception:
            pass

    task = asyncio.create_task(background_worker(), name="OmniSym-BackgroundWorker")
    task.add_done_callback(_on_task_done)
    tg_task = asyncio.create_task(run_telegram_listener(), name="OmniSym-TelegramListener")
    tg_task.add_done_callback(_on_task_done)
    scanner_task = asyncio.create_task(run_periodic_quick_scanner(), name="OmniSym-PeriodicQuickScanner")
    scanner_task.add_done_callback(_on_task_done)
    disk_task = asyncio.create_task(run_periodic_disk_monitor(), name="OmniSym-DiskSpaceMonitor")
    disk_task.add_done_callback(_on_task_done)

    startup_scan_task = None
    if settings_db.get("scan_on_startup", False):
        async def _deferred_startup_scan():
            await asyncio.sleep(2)
            from app.scanner import scanner_service
            if scanner_service.status != "scanning":
                logger.info("Scanner: lancement non bloquant du scan au démarrage (SCAN_ON_STARTUP=true)...")
                await scanner_service.start_scan(force=False, force_full=False)

        startup_scan_task = asyncio.create_task(_deferred_startup_scan(), name="OmniSym-StartupScan")
        startup_scan_task.add_done_callback(_on_task_done)

    boot_ms = (time.perf_counter() - t_boot) * 1000.0
    logger.info(
        f"Démarrage OmniSym v{APP_VERSION} prêt en {boot_ms:.0f} ms "
        f"(scan_on_startup={bool(settings_db.get('scan_on_startup', False))})."
    )
    yield
    task.cancel()
    tg_task.cancel()
    scanner_task.cancel()
    disk_task.cancel()
    if startup_scan_task and not startup_scan_task.done():
        startup_scan_task.cancel()


app = FastAPI(title="OmniSym - Fast Multi-Debrid Symlink & Download Client", version=APP_VERSION, lifespan=lifespan)


# --- AUTHENTIFICATION OPTIONNELLE (UI + API QBITTORRENT) ---
@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    req_user = settings_db.get("username", "").strip()
    req_pass = settings_db.get("password", "").strip()
    if not req_user or not req_pass:
        return await call_next(request)

    if request.url.path == "/api/v2/auth/login":
        return await call_next(request)

    # Autoriser les ressources statiques et PWA même si non authentifié pour afficher l'UI et permettre l'installation PWA
    if request.url.path.startswith("/static/") or request.url.path in (
        "/manifest.json",
        "/sw.js",
        "/favicon.ico",
        "/share-target",
    ):
        return await call_next(request)

    if request.cookies.get("SID") == hashlib.sha256(f"{req_user}:{req_pass}".encode()).hexdigest()[:32]:
        return await call_next(request)

    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Basic "):
        try:
            decoded = base64.b64decode(auth_header[6:]).decode("utf-8")
            u, p = decoded.split(":", 1)
            if secrets.compare_digest(u, req_user) and secrets.compare_digest(p, req_pass):
                return await call_next(request)
        except Exception:
            pass

    if request.url.path.startswith("/api/"):
        return PlainTextResponse("Forbidden", status_code=403)
    return Response(
        content="Authentification requise",
        status_code=401,
        headers={"WWW-Authenticate": 'Basic realm="OmniSym"'},
    )


# Enregistrement des routeurs
app.include_router(qbittorrent.router)
app.include_router(web.router)
app.include_router(scanner.router)
app.include_router(finder.router)
app.include_router(speedtest.router)
app.include_router(wanted.router)

STATIC_DIR = Path(__file__).resolve().parent / "static"
class _RevalidatingStaticFiles(StaticFiles):
    async def get_response(self, path, scope):
        resp = await super().get_response(path, scope)
        if resp.status_code in (200, 304) and path.lower().endswith((".js", ".css")):
            resp.headers.setdefault("Cache-Control", "no-cache")
        return resp


app.mount("/static", _RevalidatingStaticFiles(directory=STATIC_DIR), name="static")


@app.api_route("/manifest.json", methods=["GET", "HEAD"], include_in_schema=False)
async def pwa_manifest():
    return FileResponse(STATIC_DIR / "manifest.json", media_type="application/manifest+json")


@app.api_route("/sw.js", methods=["GET", "HEAD"], include_in_schema=False)
async def pwa_service_worker():
    return FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/"},
    )


@app.api_route("/favicon.ico", methods=["GET", "HEAD"], include_in_schema=False)
async def pwa_favicon():
    return FileResponse(STATIC_DIR / "icons" / "icon-192.png", media_type="image/png")
