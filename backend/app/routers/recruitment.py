from __future__ import annotations

from datetime import datetime, timezone
import uuid
from fastapi import APIRouter, HTTPException, Query

from ..database import db_session, jdumps, jloads
from ..models import ApplicationCreate, ConsentUpdate, OpportunityCreate, TeamOfferCreate
from ..services.matching import discover_teams_for_recruiter, match_jobs_for_user

router = APIRouter(prefix="/api/recruitment", tags=["recruitment"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _serialize_opp(r) -> dict:
    return {
        "id": r["id"],
        "org_name": r["org_name"],
        "title": r["title"],
        "opportunity_type": r["opportunity_type"],
        "target_mode": r["target_mode"],
        "location": r["location"],
        "remote_policy": r["remote_policy"],
        "international_eligible": bool(r["international_eligible"]),
        "salary_min": r["salary_min"],
        "salary_max": r["salary_max"],
        "currency": r["currency"],
        "required_skills": jloads(r["required_skills_json"], []),
        "preferred_skills": jloads(r["preferred_skills_json"], []),
        "required_team_tracks": jloads(r["required_team_tracks_json"], []),
        "min_experience_years": r["min_experience_years"],
        "domain": r["domain"],
        "description": r["description"],
        "status": r["status"],
        "created_at": r["created_at"],
    }


@router.get("/opportunities")
def list_opportunities(target_mode: str | None = None):
    with db_session() as conn:
        if target_mode:
            rows = conn.execute(
                "SELECT * FROM opportunities WHERE target_mode = ? OR target_mode = 'both' ORDER BY created_at DESC",
                (target_mode,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM opportunities ORDER BY created_at DESC").fetchall()
        return [_serialize_opp(r) for r in rows]


@router.post("/opportunities", status_code=201)
def create_opportunity(payload: OpportunityCreate):
    oid = f"opp_{uuid.uuid4().hex[:8]}"
    now = _now()
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO opportunities (
                id, org_name, title, opportunity_type, target_mode, location, remote_policy,
                international_eligible, salary_min, salary_max, currency, required_skills_json,
                preferred_skills_json, required_team_tracks_json, min_experience_years, domain,
                description, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)
            """,
            (
                oid,
                payload.org_name,
                payload.title,
                payload.opportunity_type,
                payload.target_mode,
                payload.location,
                payload.remote_policy,
                1 if payload.international_eligible else 0,
                payload.salary_min,
                payload.salary_max,
                payload.currency,
                jdumps(payload.required_skills),
                jdumps(payload.preferred_skills),
                jdumps(payload.required_team_tracks),
                payload.min_experience_years,
                payload.domain,
                payload.description,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM opportunities WHERE id = ?", (oid,)).fetchone()
        return _serialize_opp(row)


@router.get("/jobs/match/{user_id}")
def get_job_matches(user_id: str):
    with db_session() as conn:
        try:
            return match_jobs_for_user(conn, user_id)
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))


@router.get("/teams/discover")
def discover_teams(
    required_skills: str | None = Query(None, description="Comma-separated skills"),
    required_tracks: str | None = Query(None, description="Comma-separated tracks"),
    domain: str | None = None,
    blind_mode: bool = False,
):
    skills = [s.strip() for s in required_skills.split(",")] if required_skills else []
    tracks = [t.strip() for t in required_tracks.split(",")] if required_tracks else []
    with db_session() as conn:
        return discover_teams_for_recruiter(
            conn,
            required_skills=skills,
            required_tracks=tracks,
            domain=domain,
            blind_mode=blind_mode,
        )


@router.get("/team-offers")
def list_team_offers(team_id: str | None = None):
    with db_session() as conn:
        if team_id:
            rows = conn.execute(
                """
                SELECT o.*, t.name as team_name
                FROM team_recruitment_offers o
                JOIN teams t ON t.id = o.team_id
                WHERE o.team_id = ?
                ORDER BY o.created_at DESC
                """,
                (team_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT o.*, t.name as team_name
                FROM team_recruitment_offers o
                JOIN teams t ON t.id = o.team_id
                ORDER BY o.created_at DESC
                """
            ).fetchall()
        return [
            {
                "id": r["id"],
                "opportunity_id": r["opportunity_id"],
                "org_name": r["org_name"],
                "title": r["title"],
                "engagement_type": r["engagement_type"],
                "team_id": r["team_id"],
                "team_name": r["team_name"],
                "compensation": r["compensation"],
                "message": r["message"],
                "status": r["status"],
                "member_consents": jloads(r["member_consents_json"], {}),
                "created_at": r["created_at"],
            }
            for r in rows
        ]


@router.post("/team-offers", status_code=201)
def create_team_offer(payload: TeamOfferCreate):
    with db_session() as conn:
        team = conn.execute("SELECT * FROM teams WHERE id = ?", (payload.team_id,)).fetchone()
        if not team:
            raise HTTPException(status_code=404, detail="Team not found")
        members = conn.execute(
            """
            SELECT u.id, u.name FROM team_members tm
            JOIN users u ON u.id = tm.user_id
            WHERE tm.team_id = ?
            """,
            (payload.team_id,),
        ).fetchall()
        consents = {m["id"]: {"name": m["name"], "decision": "pending"} for m in members}
        offer_id = f"off_{uuid.uuid4().hex[:8]}"
        now = _now()
        conn.execute(
            """
            INSERT INTO team_recruitment_offers (
                id, opportunity_id, org_name, title, engagement_type, team_id,
                compensation, message, status, member_consents_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'awaiting_member_consent', ?, ?)
            """,
            (
                offer_id,
                payload.opportunity_id,
                payload.org_name,
                payload.title,
                payload.engagement_type,
                payload.team_id,
                payload.compensation,
                payload.message,
                jdumps(consents),
                now,
            ),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (id, event_type, actor, target_id, summary, details_json, created_at)
            VALUES (?, 'team_offer_sent', ?, ?, ?, ?, ?)
            """,
            (
                f"aud_{uuid.uuid4().hex[:10]}",
                payload.org_name,
                offer_id,
                f"{payload.org_name} proposed whole-team offer '{payload.title}' to team {team['name']} (consent gated)",
                jdumps({"team_id": payload.team_id}),
                now,
            ),
        )
        return {
            "id": offer_id,
            "org_name": payload.org_name,
            "title": payload.title,
            "engagement_type": payload.engagement_type,
            "team_id": payload.team_id,
            "team_name": team["name"],
            "compensation": payload.compensation,
            "message": payload.message,
            "status": "awaiting_member_consent",
            "member_consents": consents,
            "created_at": now,
        }


@router.post("/team-offers/{offer_id}/consent")
def respond_team_offer_consent(offer_id: str, payload: ConsentUpdate):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM team_recruitment_offers WHERE id = ?", (offer_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Team offer not found")
        consents = jloads(row["member_consents_json"], {})
        if payload.user_id not in consents:
            raise HTTPException(status_code=404, detail="User is not a member of this team offer")

        consents[payload.user_id]["decision"] = payload.decision
        decisions = [v["decision"] for v in consents.values()]
        if "declined" in decisions:
            new_status = "declined_by_member"
        elif all(d == "approved" for d in decisions):
            new_status = "all_members_consented"
        else:
            new_status = "awaiting_member_consent"

        conn.execute(
            "UPDATE team_recruitment_offers SET member_consents_json = ?, status = ? WHERE id = ?",
            (jdumps(consents), new_status, offer_id),
        )
        return {
            "id": offer_id,
            "status": new_status,
            "member_consents": consents,
        }


@router.get("/applications")
def list_applications():
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM applications ORDER BY created_at DESC").fetchall()
        return [
            {
                **dict(r),
                "explanation": jloads(r["explanation_json"], {}),
            }
            for r in rows
        ]


@router.post("/applications", status_code=201)
def create_application(payload: ApplicationCreate):
    with db_session() as conn:
        opp = conn.execute("SELECT * FROM opportunities WHERE id = ?", (payload.opportunity_id,)).fetchone()
        if not opp:
            raise HTTPException(status_code=404, detail="Opportunity not found")
        app_id = f"app_{uuid.uuid4().hex[:8]}"
        now = _now()
        match_score = 0.0
        explanation = {}
        if payload.applicant_type == "individual" and payload.user_id:
            matches = match_jobs_for_user(conn, payload.user_id)
            hit = next((m for m in matches if m["opportunity"]["id"] == payload.opportunity_id), None)
            if hit:
                match_score = hit["match_score"]
                explanation = {"why_it_matches": hit["why_it_matches"], "gaps": hit["missing_qualifications"]}
        conn.execute(
            """
            INSERT INTO applications (id, opportunity_id, applicant_type, user_id, team_id, status, match_score, explanation_json, cover_note, created_at)
            VALUES (?, ?, ?, ?, ?, 'submitted', ?, ?, ?, ?)
            """,
            (
                app_id,
                payload.opportunity_id,
                payload.applicant_type,
                payload.user_id,
                payload.team_id,
                match_score,
                jdumps(explanation),
                payload.cover_note,
                now,
            ),
        )
        return {
            "id": app_id,
            "opportunity_id": payload.opportunity_id,
            "applicant_type": payload.applicant_type,
            "user_id": payload.user_id,
            "team_id": payload.team_id,
            "status": "submitted",
            "match_score": match_score,
            "explanation": explanation,
            "created_at": now,
        }
