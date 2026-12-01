from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.app.database import jdumps, jloads


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def recompute_user_profile(conn, user_id: str) -> dict[str, Any]:
    """
    Continuously update a user's dynamic profile from verified evidence,
    completed team tasks, and peer evaluations.
    """
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user:
        raise ValueError(f"User '{user_id}' not found")

    skills: list[dict[str, Any]] = jloads(user["skills_json"], [])
    ev_rows = conn.execute("SELECT * FROM skill_evidence WHERE user_id = ?", (user_id,)).fetchall()

    # Group non-rejected evidence by lowercase skill name
    by_skill: dict[str, list[Any]] = {}
    for ev in ev_rows:
        if ev["status"] == "flagged_confirmed":
            continue
        by_skill.setdefault(ev["skill_name"].strip().lower(), []).append(ev)

    seen_skill_names = {s["name"].strip().lower() for s in skills}
    for skill in skills:
        key = skill["name"].strip().lower()
        evs = by_skill.get(key, [])
        if evs:
            # Weight verified items higher than flagged/under_review
            weights = []
            scores = []
            confs = []
            ev_ids = []
            for ev in evs:
                w = 1.0 if ev["status"] == "verified" else 0.35
                weights.append(w * max(0.2, float(ev["confidence"])))
                scores.append(float(ev["quality_score"]))
                confs.append(float(ev["confidence"]) * (1.0 if ev["status"] == "verified" else 0.5))
                ev_ids.append(ev["id"])
            w_sum = sum(weights) or 1.0
            avg_score = sum(w * s for w, s in zip(weights, scores)) / w_sum
            # Confidence increases with multiple independent verified artifacts
            best_conf = max(confs)
            multi_bonus = min(0.12, 0.04 * (len([e for e in evs if e["status"] == "verified"]) - 1))
            skill["verified_level"] = round(avg_score, 2)
            skill["confidence"] = round(min(0.98, best_conf + multi_bonus), 2)
            skill["evidence_count"] = len(evs)
            skill["evidence_ids"] = ev_ids
        else:
            skill["verified_level"] = 0.0
            skill["confidence"] = 0.0
            skill["evidence_count"] = 0
            skill["evidence_ids"] = []

    # Add newly demonstrated skills not yet listed manually
    for key, evs in by_skill.items():
        if key not in seen_skill_names and evs:
            verified_evs = [e for e in evs if e["status"] == "verified"]
            if not verified_evs:
                continue
            avg_q = sum(float(e["quality_score"]) for e in verified_evs) / len(verified_evs)
            max_c = max(float(e["confidence"]) for e in verified_evs)
            is_non_coding = all(bool(e["is_non_coding"]) for e in verified_evs)
            skills.append(
                {
                    "name": verified_evs[0]["skill_name"],
                    "category": "non_technical" if is_non_coding else "technical",
                    "track": "product_design" if is_non_coding else "backend",
                    "self_rating": round(avg_q, 1),
                    "verified_level": round(avg_q, 2),
                    "confidence": round(max_c, 2),
                    "years_experience": 1.0,
                    "evidence_count": len(verified_evs),
                    "evidence_ids": [e["id"] for e in verified_evs],
                }
            )

    # Recompute collaboration & reliability from peer evaluations and completed tasks
    peer_rows = conn.execute("SELECT * FROM peer_evaluations WHERE evaluatee_id = ?", (user_id,)).fetchall()
    if peer_rows:
        collab_avg = sum(
            (float(p["collaboration_rating"]) + float(p["communication_rating"]) + float(p["non_coding_rating"])) / 15.0
            for p in peer_rows
        ) / len(peer_rows)
        collab_score = round(min(0.99, max(0.50, 0.35 * float(user["collaboration_score"]) + 0.65 * collab_avg)), 2)
    else:
        collab_score = float(user["collaboration_score"])

    done_tasks = conn.execute(
        "SELECT COUNT(*) as c FROM team_tasks WHERE assignee_id = ? AND status = 'done'",
        (user_id,),
    ).fetchone()["c"]
    total_tasks = conn.execute(
        "SELECT COUNT(*) as c FROM team_tasks WHERE assignee_id = ?",
        (user_id,),
    ).fetchone()["c"]
    if total_tasks > 0:
        completion_ratio = done_tasks / total_tasks
        reliability_score = round(min(0.99, max(0.55, 0.55 * float(user["reliability_score"]) + 0.45 * (0.55 + 0.45 * completion_ratio))), 2)
    else:
        reliability_score = float(user["reliability_score"])

    history = jloads(user["skill_history_json"], [])
    verified_skills = [s for s in skills if s["verified_level"] > 0]
    avg_verified = round(
        sum(s["verified_level"] for s in verified_skills) / len(verified_skills), 2
    ) if verified_skills else 0.0

    snapshot = {
        "timestamp": _now_iso()[:10],
        "verified_skill_count": len(verified_skills),
        "avg_verified_level": avg_verified,
        "collaboration_score": collab_score,
        "reliability_score": reliability_score,
    }
    if not history or history[-1] != snapshot:
        history.append(snapshot)
        history = history[-12:]

    now = _now_iso()
    conn.execute(
        """
        UPDATE users
        SET skills_json = ?, collaboration_score = ?, reliability_score = ?, skill_history_json = ?, updated_at = ?
        WHERE id = ?
        """,
        (jdumps(skills), collab_score, reliability_score, jdumps(history), now, user_id),
    )

    return {
        "user_id": user_id,
        "skills": skills,
        "collaboration_score": collab_score,
        "reliability_score": reliability_score,
        "skill_history": history,
    }


def serialize_user(row, viewer_mode: str = "owner", blind_mode: bool = False) -> dict[str, Any]:
    """Serialize a user row while respecting privacy/visibility controls and optional blind-credential mode."""
    vis = jloads(row["visibility_settings_json"], {})
    emp = jloads(row["employment_prefs_json"], {})
    integrations = jloads(row["integrations_json"], {})

    if blind_mode:
        return {
            "id": row["id"],
            "name": f"Candidate-{row['id'][-4:].upper()}",
            "headline": row["headline"],
            "bio": row["bio"],
            "location": "Redacted (Blind Review)",
            "country": "Redacted",
            "timezone_offset": row["timezone_offset"],
            "availability_hours": row["availability_hours"],
            "active_window": row["active_window"],
            "communication_style": row["communication_style"],
            "working_style": row["working_style"],
            "leadership_preference": row["leadership_preference"],
            "collaboration_preference": row["collaboration_preference"],
            "experience_years": row["experience_years"],
            "career_ambitions": row["career_ambitions"],
            "domain_interests": jloads(row["domain_interests_json"], []),
            "skills": jloads(row["skills_json"], []),
            "employment_prefs": {k: v for k, v in emp.items() if k != "min_salary_usd"} if not vis.get("show_salary_expectations") else emp,
            "integrations": {"github_stats": integrations.get("github_stats", {})},
            "past_achievements": jloads(row["past_achievements_json"], []),
            "visibility_settings": vis,
            "collaboration_score": row["collaboration_score"],
            "reliability_score": row["reliability_score"],
            "skill_history": jloads(row["skill_history_json"], []),
            "blind_mode": True,
        }

    show_salary = viewer_mode == "owner" or vis.get("show_salary_expectations", False)
    show_location = viewer_mode == "owner" or vis.get("show_location", True)
    if not show_salary:
        emp = {**emp, "min_salary_usd": None}

    return {
        "id": row["id"],
        "name": row["name"],
        "headline": row["headline"],
        "bio": row["bio"],
        "location": row["location"] if show_location else "Hidden by user",
        "country": row["country"] if show_location else "Hidden",
        "timezone_offset": row["timezone_offset"],
        "availability_hours": row["availability_hours"],
        "active_window": row["active_window"],
        "communication_style": row["communication_style"],
        "working_style": row["working_style"],
        "leadership_preference": row["leadership_preference"],
        "collaboration_preference": row["collaboration_preference"],
        "experience_years": row["experience_years"],
        "career_ambitions": row["career_ambitions"],
        "domain_interests": jloads(row["domain_interests_json"], []),
        "skills": jloads(row["skills_json"], []),
        "employment_prefs": emp,
        "integrations": integrations,
        "past_achievements": jloads(row["past_achievements_json"], []),
        "visibility_settings": vis,
        "collaboration_score": row["collaboration_score"],
        "reliability_score": row["reliability_score"],
        "skill_history": jloads(row["skill_history_json"], []),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
