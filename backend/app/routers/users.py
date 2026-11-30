from __future__ import annotations

from datetime import datetime, timezone
import uuid
from fastapi import APIRouter, HTTPException, Query

from ..database import db_session, jdumps, jloads
from ..models import UserCreate, UserUpdate
from ..services.github_integration import fetch_github_profile_summary
from ..services.profile_evolution import recompute_user_profile, serialize_user

router = APIRouter(prefix="/api/users", tags=["users"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.get("")
def list_users(
    viewer_mode: str = Query("owner"),
    blind_mode: bool = Query(False),
    track: str | None = None,
):
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM users ORDER BY collaboration_score DESC, name ASC").fetchall()
        out = [serialize_user(r, viewer_mode=viewer_mode, blind_mode=blind_mode) for r in rows]
        if track:
            out = [u for u in out if any(s.get("track") == track for s in u["skills"])]
        return out


@router.get("/{user_id}")
def get_user(user_id: str, viewer_mode: str = Query("owner"), blind_mode: bool = Query(False)):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found")
        user_data = serialize_user(row, viewer_mode=viewer_mode, blind_mode=blind_mode)

        ev_rows = conn.execute(
            "SELECT * FROM skill_evidence WHERE user_id = ? ORDER BY created_at DESC", (user_id,)
        ).fetchall()
        evidence = [
            {
                "id": e["id"],
                "skill_name": e["skill_name"],
                "source_type": e["source_type"],
                "title": e["title"],
                "description": e["description"],
                "artifact_url": None if blind_mode else e["artifact_url"],
                "is_non_coding": bool(e["is_non_coding"]),
                "metrics": jloads(e["metrics_json"], {}),
                "quality_score": e["quality_score"],
                "confidence": e["confidence"],
                "anomaly_flags": jloads(e["anomaly_flags_json"], []),
                "status": e["status"],
                "created_at": e["created_at"],
            }
            for e in ev_rows
        ]

        team_rows = conn.execute(
            """
            SELECT t.id, t.name, t.project_title, t.status, t.collaboration_score, tm.role_in_team
            FROM team_members tm
            JOIN teams t ON t.id = tm.team_id
            WHERE tm.user_id = ?
            """,
            (user_id,),
        ).fetchall()

        peer_rows = conn.execute(
            "SELECT * FROM peer_evaluations WHERE evaluatee_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()

        show_peers = viewer_mode == "owner" or user_data["visibility_settings"].get("show_peer_reviews", True)
        return {
            **user_data,
            "evidence": evidence,
            "teams": [dict(t) for t in team_rows],
            "peer_evaluations": [
                {
                    "id": p["id"],
                    "team_id": p["team_id"],
                    "technical_rating": p["technical_rating"],
                    "collaboration_rating": p["collaboration_rating"],
                    "non_coding_rating": p["non_coding_rating"],
                    "communication_rating": p["communication_rating"],
                    "feedback": p["feedback"],
                    "created_at": p["created_at"],
                }
                for p in peer_rows
            ]
            if show_peers
            else [],
        }


@router.post("", status_code=201)
def create_user(payload: UserCreate):
    user_id = f"usr_{uuid.uuid4().hex[:8]}"
    now = _now()
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO users (
                id, name, headline, bio, location, country, timezone_offset, availability_hours,
                active_window, communication_style, working_style, leadership_preference,
                collaboration_preference, experience_years, career_ambitions, domain_interests_json,
                skills_json, employment_prefs_json, integrations_json, past_achievements_json,
                visibility_settings_json, collaboration_score, reliability_score, skill_history_json,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0.82, 0.85, ?, ?, ?)
            """,
            (
                user_id,
                payload.name,
                payload.headline,
                payload.bio,
                payload.location,
                payload.country,
                payload.timezone_offset,
                payload.availability_hours,
                payload.active_window,
                payload.communication_style,
                payload.working_style,
                payload.leadership_preference,
                payload.collaboration_preference,
                payload.experience_years,
                payload.career_ambitions,
                jdumps(payload.domain_interests),
                jdumps([s.model_dump() for s in payload.skills]),
                jdumps(payload.employment_prefs.model_dump()),
                jdumps(payload.integrations.model_dump()),
                jdumps(payload.past_achievements),
                jdumps(payload.visibility_settings.model_dump()),
                jdumps(
                    [
                        {
                            "timestamp": now[:10],
                            "verified_skill_count": 0,
                            "avg_verified_level": 0.0,
                            "collaboration_score": 0.82,
                            "reliability_score": 0.85,
                        }
                    ]
                ),
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return serialize_user(row)


@router.patch("/{user_id}")
def update_user(user_id: str, payload: UserUpdate):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found")

        updates: dict[str, str | float | int] = {}
        simple_fields = [
            "headline",
            "bio",
            "location",
            "timezone_offset",
            "availability_hours",
            "active_window",
            "communication_style",
            "working_style",
            "leadership_preference",
            "collaboration_preference",
            "career_ambitions",
        ]
        for f in simple_fields:
            val = getattr(payload, f)
            if val is not None:
                updates[f] = val

        if payload.domain_interests is not None:
            updates["domain_interests_json"] = jdumps(payload.domain_interests)
        if payload.skills is not None:
            updates["skills_json"] = jdumps([s.model_dump() for s in payload.skills])
        if payload.employment_prefs is not None:
            updates["employment_prefs_json"] = jdumps(payload.employment_prefs.model_dump())
        if payload.integrations is not None:
            updates["integrations_json"] = jdumps(payload.integrations.model_dump())
        if payload.past_achievements is not None:
            updates["past_achievements_json"] = jdumps(payload.past_achievements)
        if payload.visibility_settings is not None:
            updates["visibility_settings_json"] = jdumps(payload.visibility_settings.model_dump())

        if updates:
            updates["updated_at"] = _now()
            set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
            conn.execute(
                f"UPDATE users SET {set_clause} WHERE id = ?",
                (*updates.values(), user_id),
            )

        recompute_user_profile(conn, user_id)
        updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return serialize_user(updated)


@router.post("/{user_id}/sync-github")
def sync_github(user_id: str, github_username: str | None = None):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found")
        integrations = jloads(row["integrations_json"], {})
        uname = github_username or integrations.get("github_username") or row["name"].lower().replace(" ", "")
        summary = fetch_github_profile_summary(uname)
        integrations["github_username"] = uname
        integrations["github_stats"] = summary
        conn.execute(
            "UPDATE users SET integrations_json = ?, updated_at = ? WHERE id = ?",
            (jdumps(integrations), _now(), user_id),
        )
        return {"user_id": user_id, "integrations": integrations}
