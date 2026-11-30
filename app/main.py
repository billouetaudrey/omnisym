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


async def run_periodic_dead_links_checker():
    """Vérification automatique, discrète et ultra-légère des liens morts en arrière-plan."""
    logger.info("Démarrage du vérificateur périodique discret des liens morts.")
    await asyncio.sleep(60)
    last_check_time = time.time()
    while True:
        try:
            await asyncio.sleep(30)
            from app.config import settings_db
            from app.scanner import scanner_service

            interval_hours = int(settings_db.get("dead_links_check_interval", 6))
            if interval_hours > 0:
                now = time.time()
                if now - last_check_time >= interval_hours * 3600:
                    last_check_time = now
                    logger.debug(
                        f"Scanner: vérification périodique discrète des liens morts (intervalle: {interval_hours}h)..."
                    )
                    await scanner_service.check_dead_links_fast()
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.warning(f"Scanner: erreur vérificateur périodique liens morts: {e}")
            await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(app_instance: FastAPI):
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
    scanner_task = asyncio.create_task(run_periodic_dead_links_checker(), name="OmniSym-PeriodicDeadLinksChecker")
    scanner_task.add_done_callback(_on_task_done)
    yield
    task.cancel()
    tg_task.cancel()
    scanner_task.cancel()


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
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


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
