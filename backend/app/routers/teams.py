from __future__ import annotations

from datetime import datetime, timezone
import uuid
from fastapi import APIRouter, HTTPException

from ..database import db_session, jdumps, jloads
from ..models import (
    DocUpsert,
    MessageCreate,
    MilestoneCreate,
    PeerEvaluationCreate,
    SubmissionCreate,
    TaskCreate,
    TaskUpdate,
    TeamCreate,
    TeamFormationRequest,
)
from ..services.profile_evolution import recompute_user_profile
from ..services.team_formation import form_optimal_teams

router = APIRouter(prefix="/api/teams", tags=["teams"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _serialize_team(conn, row) -> dict:
    members = conn.execute(
        """
        SELECT u.id, u.name, u.headline, u.timezone_offset, u.collaboration_score, u.skills_json, tm.role_in_team
        FROM team_members tm
        JOIN users u ON u.id = tm.user_id
        WHERE tm.team_id = ?
        """,
        (row["id"],),
    ).fetchall()
    member_list = []
    for m in members:
        skills = jloads(m["skills_json"], [])
        member_list.append(
            {
                "user_id": m["id"],
                "name": m["name"],
                "headline": m["headline"],
                "role_in_team": m["role_in_team"],
                "timezone_offset": m["timezone_offset"],
                "collaboration_score": m["collaboration_score"],
                "top_skills": [s["name"] for s in skills[:4]],
            }
        )
    return {
        "id": row["id"],
        "name": row["name"],
        "tagline": row["tagline"],
        "hackathon_id": row["hackathon_id"],
        "project_title": row["project_title"],
        "project_summary": row["project_summary"],
        "project_type": row["project_type"],
        "status": row["status"],
        "formation_rationale": jloads(row["formation_rationale_json"], {}),
        "collective_skills": jloads(row["collective_skills_json"], []),
        "collaboration_score": row["collaboration_score"],
        "delivery_score": row["delivery_score"],
        "availability_status": row["availability_status"],
        "github_repo": row["github_repo"],
        "demo_url": row["demo_url"],
        "created_at": row["created_at"],
        "members": member_list,
    }


@router.post("/form")
def run_team_formation(req: TeamFormationRequest):
    with db_session() as conn:
        return form_optimal_teams(conn, req)


@router.get("")
def list_teams():
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM teams ORDER BY collaboration_score DESC, created_at DESC").fetchall()
        return [_serialize_team(conn, r) for r in rows]


@router.post("", status_code=201)
def create_team(payload: TeamCreate):
    team_id = f"tm_{uuid.uuid4().hex[:8]}"
    now = _now()
    with db_session() as conn:
        collective_skills: set[str] = set()
        for uid in payload.member_roles.keys():
            u = conn.execute("SELECT skills_json FROM users WHERE id = ?", (uid,)).fetchone()
            if not u:
                raise HTTPException(status_code=404, detail=f"Member '{uid}' not found")
            for s in jloads(u["skills_json"], []):
                collective_skills.add(s["name"])

        conn.execute(
            """
            INSERT INTO teams (
                id, name, tagline, hackathon_id, project_title, project_summary,
                project_type, status, formation_rationale_json, collective_skills_json,
                collaboration_score, delivery_score, availability_status, github_repo, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, 0.87, 0.85, 'open_to_opportunities', ?, ?)
            """,
            (
                team_id,
                payload.name,
                payload.tagline,
                payload.hackathon_id,
                payload.project_title,
                payload.project_summary,
                payload.project_type,
                jdumps(payload.formation_rationale),
                jdumps(sorted(collective_skills)),
                payload.github_repo or f"https://github.com/cohertia/{team_id}",
                now,
            ),
        )

        for uid, role in payload.member_roles.items():
            conn.execute(
                "INSERT INTO team_members (team_id, user_id, role_in_team, joined_at) VALUES (?, ?, ?, ?)",
                (team_id, uid, role, now),
            )

        # Seed starter milestone and welcome doc so workspace is immediately usable
        conn.execute(
            """
            INSERT INTO team_milestones (id, team_id, title, description, target_date, status, progress_pct)
            VALUES (?, ?, 'Architecture & Problem Scope', 'Align on problem statement, data model, and task ownership.', '2026-12-05', 'in_progress', 25)
            """,
            (f"ms_{uuid.uuid4().hex[:8]}", team_id),
        )
        first_uid = next(iter(payload.member_roles.keys()))
        conn.execute(
            """
            INSERT INTO team_docs (id, team_id, title, content, author_id, updated_at)
            VALUES (?, ?, 'Project Brief & Architecture', ?, ?, ?)
            """,
            (
                f"doc_{uuid.uuid4().hex[:8]}",
                team_id,
                f"# {payload.project_title}\n\n{payload.project_summary}\n\n## Team Roles\n"
                + "\n".join(f"- **{uid}**: {role}" for uid, role in payload.member_roles.items()),
                first_uid,
                now,
            ),
        )

        row = conn.execute("SELECT * FROM teams WHERE id = ?", (team_id,)).fetchone()
        return _serialize_team(conn, row)


@router.get("/{team_id}/workspace")
def get_team_workspace(team_id: str):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM teams WHERE id = ?", (team_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Team not found")
        team = _serialize_team(conn, row)
        tasks = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM team_tasks WHERE team_id = ? ORDER BY created_at DESC", (team_id,)
            ).fetchall()
        ]
        milestones = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM team_milestones WHERE team_id = ? ORDER BY target_date ASC", (team_id,)
            ).fetchall()
        ]
        messages = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM team_messages WHERE team_id = ? ORDER BY created_at ASC", (team_id,)
            ).fetchall()
        ]
        docs = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM team_docs WHERE team_id = ? ORDER BY updated_at DESC", (team_id,)
            ).fetchall()
        ]
        submissions = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM project_submissions WHERE team_id = ? ORDER BY submitted_at DESC", (team_id,)
            ).fetchall()
        ]
        peer_evals = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM peer_evaluations WHERE team_id = ? ORDER BY created_at DESC", (team_id,)
            ).fetchall()
        ]
        offers = [
            {
                **dict(r),
                "member_consents": jloads(r["member_consents_json"], {}),
            }
            for r in conn.execute(
                "SELECT * FROM team_recruitment_offers WHERE team_id = ? ORDER BY created_at DESC", (team_id,)
            ).fetchall()
        ]
        return {
            "team": team,
            "tasks": tasks,
            "milestones": milestones,
            "messages": messages,
            "docs": docs,
            "submissions": submissions,
            "peer_evaluations": peer_evals,
            "recruitment_offers": offers,
        }


@router.post("/{team_id}/tasks", status_code=201)
def add_task(team_id: str, payload: TaskCreate):
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM teams WHERE id = ?", (team_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Team not found")
        tid = f"tsk_{uuid.uuid4().hex[:8]}"
        now = _now()
        conn.execute(
            """
            INSERT INTO team_tasks (id, team_id, title, description, assignee_id, category, complexity, status, due_date, evidence_url, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'todo', ?, ?, ?)
            """,
            (
                tid,
                team_id,
                payload.title,
                payload.description,
                payload.assignee_id,
                payload.category,
                payload.complexity,
                payload.due_date,
                payload.evidence_url,
                now,
            ),
        )
        return dict(conn.execute("SELECT * FROM team_tasks WHERE id = ?", (tid,)).fetchone())


@router.patch("/{team_id}/tasks/{task_id}")
def update_task(team_id: str, task_id: str, payload: TaskUpdate):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM team_tasks WHERE id = ? AND team_id = ?", (task_id, team_id)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Task not found")
        new_status = payload.status or row["status"]
        new_assignee = payload.assignee_id if payload.assignee_id is not None else row["assignee_id"]
        new_ev = payload.evidence_url if payload.evidence_url is not None else row["evidence_url"]
        conn.execute(
            "UPDATE team_tasks SET status = ?, assignee_id = ?, evidence_url = ? WHERE id = ?",
            (new_status, new_assignee, new_ev, task_id),
        )
        if new_status == "done" and new_assignee:
            recompute_user_profile(conn, new_assignee)
        return dict(conn.execute("SELECT * FROM team_tasks WHERE id = ?", (task_id,)).fetchone())


@router.post("/{team_id}/milestones", status_code=201)
def add_milestone(team_id: str, payload: MilestoneCreate):
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM teams WHERE id = ?", (team_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Team not found")
        mid = f"ms_{uuid.uuid4().hex[:8]}"
        conn.execute(
            "INSERT INTO team_milestones (id, team_id, title, description, target_date, status, progress_pct) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (mid, team_id, payload.title, payload.description, payload.target_date, payload.status, payload.progress_pct),
        )
        return dict(conn.execute("SELECT * FROM team_milestones WHERE id = ?", (mid,)).fetchone())


@router.post("/{team_id}/messages", status_code=201)
def post_message(team_id: str, payload: MessageCreate):
    with db_session() as conn:
        user = conn.execute("SELECT name FROM users WHERE id = ?", (payload.sender_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="Sender not found")
        msg_id = f"msg_{uuid.uuid4().hex[:8]}"
        now = _now()
        conn.execute(
            "INSERT INTO team_messages (id, team_id, sender_id, sender_name, channel, content, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (msg_id, team_id, payload.sender_id, user["name"], payload.channel, payload.content, now),
        )
        return dict(conn.execute("SELECT * FROM team_messages WHERE id = ?", (msg_id,)).fetchone())


@router.post("/{team_id}/docs", status_code=201)
def upsert_doc(team_id: str, payload: DocUpsert):
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM teams WHERE id = ?", (team_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Team not found")
        doc_id = f"doc_{uuid.uuid4().hex[:8]}"
        now = _now()
        conn.execute(
            "INSERT INTO team_docs (id, team_id, title, content, author_id, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (doc_id, team_id, payload.title, payload.content, payload.author_id, now),
        )
        return dict(conn.execute("SELECT * FROM team_docs WHERE id = ?", (doc_id,)).fetchone())


@router.post("/{team_id}/submissions", status_code=201)
def submit_project(team_id: str, payload: SubmissionCreate):
    with db_session() as conn:
        team = conn.execute("SELECT * FROM teams WHERE id = ?", (team_id,)).fetchone()
        if not team:
            raise HTTPException(status_code=404, detail="Team not found")
        sub_id = f"sub_{uuid.uuid4().hex[:8]}"
        repro = 0.55 + (0.15 if payload.has_readme else 0.0) + (0.15 if payload.has_tests else 0.0) + (0.15 if payload.has_dockerfile_or_setup else 0.0)
        func = 0.82 if payload.demo_url else 0.72
        now = _now()
        conn.execute(
            """
            INSERT INTO project_submissions (id, team_id, hackathon_id, title, summary, repo_url, demo_url, reproducibility_score, functionality_score, submitted_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (sub_id, team_id, payload.hackathon_id, payload.title, payload.summary, payload.repo_url, payload.demo_url, round(repro, 2), round(func, 2), now),
        )
        conn.execute(
            "UPDATE teams SET demo_url = COALESCE(?, demo_url), delivery_score = MIN(0.99, (delivery_score + ?) / 2.0) WHERE id = ?",
            (payload.demo_url, round((repro + func) / 2.0, 2), team_id),
        )
        return dict(conn.execute("SELECT * FROM project_submissions WHERE id = ?", (sub_id,)).fetchone())


@router.post("/{team_id}/peer-evaluations", status_code=201)
def submit_peer_evaluation(team_id: str, payload: PeerEvaluationCreate):
    with db_session() as conn:
        if payload.evaluator_id == payload.evaluatee_id:
            raise HTTPException(status_code=400, detail="Cannot self-evaluate as a peer")
        pe_id = f"pe_{uuid.uuid4().hex[:8]}"
        now = _now()
        conn.execute(
            """
            INSERT INTO peer_evaluations (id, team_id, evaluator_id, evaluatee_id, technical_rating, collaboration_rating, non_coding_rating, communication_rating, feedback, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pe_id,
                team_id,
                payload.evaluator_id,
                payload.evaluatee_id,
                payload.technical_rating,
                payload.collaboration_rating,
                payload.non_coding_rating,
                payload.communication_rating,
                payload.feedback,
                now,
            ),
        )
        recompute_user_profile(conn, payload.evaluatee_id)
        return dict(conn.execute("SELECT * FROM peer_evaluations WHERE id = ?", (pe_id,)).fetchone())
