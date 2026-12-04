from contextlib import asynccontextmanager
from pathlib import Path
from threading import Event, Thread

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import app_origin, validate_config
from .database import db_session, init_db
from .auth import Verified, now
from .routers import authentication, challenges, events, hackathons, matching, oauth, public, recruitment, recruitment_pipeline, teams, users, verification, workspaces
from .services.mail import mail_settings, run_outbox


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_config()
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
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)


@app.middleware("http")
async def protect_browser_requests(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.method not in {"GET","HEAD","OPTIONS"}:
        origin = request.headers.get("origin")
        fetch_site = request.headers.get("sec-fetch-site")
        if (origin and origin != app_origin()) or fetch_site in {"cross-site","same-site"}:
            return JSONResponse({"detail":"This request must originate from Cohertia."},status_code=403)
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options","nosniff")
    response.headers.setdefault("Referrer-Policy","no-referrer")
    response.headers.setdefault("X-Frame-Options","DENY")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control","no-store")
    elif (
    response.headers.get("content-type", "").startswith("text/html")
    and request.url.path not in {"/docs", "/redoc"}
):
        response.headers.setdefault("Content-Security-Policy",
                                    "default-src 'self'; img-src 'self' https: http:; "
                                    "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse({"detail":[{"field":".".join(map(str,error["loc"][1:])), "message":error["msg"]}
                                   for error in exc.errors()]},status_code=422)


for router in (authentication.router,oauth.router,users.router,matching.router,teams.router,hackathons.router,verification.router,recruitment.router,workspaces.router,challenges.router,events.router,recruitment_pipeline.router,public.router):
    app.include_router(router)


@app.get("/api/health")
def health():
    with db_session() as conn:
        conn.execute("SELECT 1").fetchone()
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


_DIST_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _DIST_DIR.exists():
    app.mount("/", StaticFiles(directory=_DIST_DIR, html=True), name="frontend")
