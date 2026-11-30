from __future__ import annotations

from datetime import datetime, timezone
import uuid
from fastapi import APIRouter, HTTPException

from ..database import db_session, jdumps, jloads
from ..models import HackathonCreate
from ..services.matching import recommend_hackathons_for_team

router = APIRouter(prefix="/api/hackathons", tags=["hackathons"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _serialize_hackathon(r) -> dict:
    return {
        "id": r["id"],
        "title": r["title"],
        "organizer": r["organizer"],
        "sponsor": r["sponsor"],
        "kind": r["kind"],
        "domain": r["domain"],
        "description": r["description"],
        "problem_statement": r["problem_statement"],
        "required_tracks": jloads(r["required_tracks_json"], []),
        "desired_skills": jloads(r["desired_skills_json"], []),
        "prize_pool": r["prize_pool"],
        "deadline": r["deadline"],
        "team_size_min": r["team_size_min"],
        "team_size_max": r["team_size_max"],
        "is_external": bool(r["is_external"]),
        "external_url": r["external_url"],
        "status": r["status"],
        "created_at": r["created_at"],
    }


@router.get("")
def list_hackathons(kind: str | None = None):
    with db_session() as conn:
        if kind:
            rows = conn.execute("SELECT * FROM hackathons WHERE kind = ? ORDER BY deadline ASC", (kind,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM hackathons ORDER BY deadline ASC").fetchall()
        return [_serialize_hackathon(r) for r in rows]


@router.post("", status_code=201)
def create_hackathon(payload: HackathonCreate):
    hid = f"hck_{uuid.uuid4().hex[:8]}"
    now = _now()
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO hackathons (
                id, title, organizer, sponsor, kind, domain, description, problem_statement,
                required_tracks_json, desired_skills_json, prize_pool, deadline,
                team_size_min, team_size_max, is_external, external_url, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)
            """,
            (
                hid,
                payload.title,
                payload.organizer,
                payload.sponsor,
                payload.kind,
                payload.domain,
                payload.description,
                payload.problem_statement,
                jdumps(payload.required_tracks),
                jdumps(payload.desired_skills),
                payload.prize_pool,
                payload.deadline,
                payload.team_size_min,
                payload.team_size_max,
                1 if payload.is_external else 0,
                payload.external_url,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM hackathons WHERE id = ?", (hid,)).fetchone()
        return _serialize_hackathon(row)


@router.get("/recommend/{team_id}")
def recommend_for_team(team_id: str):
    with db_session() as conn:
        try:
            return recommend_hackathons_for_team(conn, team_id)
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))
