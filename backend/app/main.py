from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .database import init_db
from .routers import governance, hackathons, recruitment, teams, users, verification
from .seed import seed_database_if_empty


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_database_if_empty()
    yield


app = FastAPI(
    title="Cohertia API",
    description="AI-Powered Hackathon Team Formation, Skill Verification & Whole-Team Recruitment Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users.router)
app.include_router(teams.router)
app.include_router(hackathons.router)
app.include_router(verification.router)
app.include_router(recruitment.router)
app.include_router(governance.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "platform": "cohertia", "version": "1.0.0"}


_DIST_DIR = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if _DIST_DIR.exists():
    app.mount("/", StaticFiles(directory=str(_DIST_DIR), html=True), name="frontend")
