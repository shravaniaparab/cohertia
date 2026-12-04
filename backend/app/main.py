from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path
from sqlite3 import OperationalError
from threading import Event, Thread
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .config import app_origin, production_mode, production_storage, validate_config
from .database import db_session, init_db
from .auth import Verified, now
from .routers import authentication, challenges, events, hackathons, matching, oauth, public, recruitment, recruitment_pipeline, teams, users, verification, workspaces
from .services.mail import mail_settings, run_outbox

logger = logging.getLogger(__name__)
_DIST_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_config()
    if production_mode():
        production_storage()
        if not (_DIST_DIR / "index.html").is_file():
            raise RuntimeError("The production frontend build is missing.")
    init_db()
    stop = Event()
    worker = None
    if mail_settings():
        worker = Thread(target=run_outbox, args=(stop,), name="cohertia-mail", daemon=True)
        worker.start()
    try:
        yield
    finally:
        if worker:
            stop.set()
            worker.join(timeout=6)


app = FastAPI(
    title="Cohertia API",
    version="2.0.0",
    lifespan=lifespan,
    docs_url=None if production_mode() else "/docs",
    redoc_url=None if production_mode() else "/redoc",
    openapi_url=None if production_mode() else "/openapi.json"
)


@app.middleware("http")
async def protect_browser_requests(request: Request, call_next):
    api_request = request.url.path.startswith("/api/")
    request_id = uuid4().hex
    try:
        response = await browser_response(request, call_next, api_request)
    except OperationalError as error:
        if "locked" in str(error).casefold() or "busy" in str(error).casefold():
            response = JSONResponse({"detail":"The database is busy. Check what was saved and try again."},
                                    status_code=503, headers={"Retry-After":"2"})
        else:
            response = JSONResponse({"detail":"Cohertia could not complete the request."}, status_code=500)
    except Exception:
        if not production_mode():
            raise
        response = JSONResponse({"detail":"Cohertia could not complete the request."}, status_code=500)
    if response.status_code >= 500:
        logger.error("Cohertia request failed id=%s method=%s status=%s", request_id, request.method, response.status_code)
    response.headers.setdefault("X-Request-ID", request_id)
    response.headers.setdefault("X-Content-Type-Options","nosniff")
    response.headers.setdefault("Referrer-Policy","no-referrer")
    response.headers.setdefault("X-Frame-Options","DENY")
    if production_mode():
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    if api_request:
        response.headers.setdefault("Cache-Control","no-store")
    elif (
    response.headers.get("content-type", "").startswith("text/html")
    and request.url.path not in {"/docs", "/redoc"}
):
        response.headers.setdefault("Content-Security-Policy",
                                    "default-src 'self'; img-src 'self' https: http:; "
                                    "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    return response


async def browser_response(request: Request, call_next, api_request: bool):
    if api_request and request.method not in {"GET","HEAD","OPTIONS"}:
        origin = request.headers.get("origin")
        fetch_site = request.headers.get("sec-fetch-site")
        if (origin and origin != app_origin()) or fetch_site in {"cross-site","same-site"}:
            return JSONResponse({"detail":"This request must originate from Cohertia."},status_code=403)
        content_length = request.headers.get("content-length")
        if content_length and content_length.isascii() and content_length.isdecimal():
            if len(content_length) > 10 or int(content_length) > 6 * 1024 * 1024:
                return JSONResponse({"detail":"The request exceeds Cohertia’s upload size limit."}, status_code=413)
    return await call_next(request)


if production_mode():
    hosts = {urlsplit(app_origin()).hostname, urlsplit(os.getenv("RENDER_EXTERNAL_URL", "")).hostname}
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=sorted(host for host in hosts if host), www_redirect=False)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse({"detail":[{"field":".".join(map(str,error["loc"][1:])), "message":error["msg"]}
                                   for error in exc.errors()]},status_code=422)


for router in (authentication.router,oauth.router,users.router,matching.router,teams.router,hackathons.router,verification.router,recruitment.router,workspaces.router,challenges.router,events.router,recruitment_pipeline.router,public.router):
    app.include_router(router)


@app.get("/api/health")
def health():
    with db_session() as conn:
        conn.execute("SELECT version FROM schema_migrations LIMIT 1").fetchone()
    return {"status":"ok","platform":"cohertia","version":"2.0.0"}


@app.get("/api/notifications")
def notifications(account: Verified):
    with db_session() as conn:
        return [dict(row) for row in conn.execute(
            """SELECT id,kind,message,created_at,read_at FROM notifications WHERE user_id=?
               ORDER BY created_at DESC LIMIT 100""", (account["user_id"],),
        )]


@app.post("/api/notifications/read")
def read_notifications(account: Verified):
    with db_session() as conn:
        conn.execute("UPDATE notifications SET read_at=? WHERE user_id=? AND read_at IS NULL", (now(),account["user_id"]))
    return {"message":"Notifications marked as read."}


if _DIST_DIR.exists():
    app.mount("/", StaticFiles(directory=_DIST_DIR, html=True), name="frontend")
