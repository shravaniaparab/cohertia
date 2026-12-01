from __future__ import annotations

from typing import Any
from backend.app.database import jloads


def _skill_lookup(skills: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {s["name"].strip().lower(): s for s in skills}


def _match_skill_name(req_skill: str, skill_map: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    target = req_skill.strip().lower()
    if target in skill_map:
        return skill_map[target]
    for k, v in skill_map.items():
        if target in k or k in target:
            return v
    return None


def match_jobs_for_user(conn, user_id: str) -> list[dict[str, Any]]:
    """Recommend full-time, internship, remote, international, research, freelance, and startup roles with explanations & gaps."""
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user:
        raise ValueError(f"User '{user_id}' not found")

    skills = jloads(user["skills_json"], [])
    smap = _skill_lookup(skills)
    emp_prefs = jloads(user["employment_prefs_json"], {})
    interests = [d.lower() for d in jloads(user["domain_interests_json"], [])]
    looking_for = set(emp_prefs.get("looking_for", []))
    min_sal = int(emp_prefs.get("min_salary_usd", 0) or 0)
    pref_locs = [l.lower() for l in emp_prefs.get("preferred_locations", [])]
    exp_years = float(user["experience_years"])

    opps = conn.execute("SELECT * FROM opportunities WHERE target_mode IN ('individual', 'both') AND status = 'open'").fetchall()
    hackathons = conn.execute("SELECT id, title, desired_skills_json, domain FROM hackathons WHERE status = 'open'").fetchall()

    results: list[dict[str, Any]] = []
    for opp in opps:
        req_skills = jloads(opp["required_skills_json"], [])
        pref_skills = jloads(opp["preferred_skills_json"], [])

        matched_required: list[dict[str, Any]] = []
        missing_required: list[str] = []
        req_scores: list[float] = []

        for rs in req_skills:
            found = _match_skill_name(rs, smap)
            if found:
                ver = float(found.get("verified_level", 0.0))
                conf = float(found.get("confidence", 0.0))
                self_r = float(found.get("self_rating", 3.0))
                eff = (0.75 * (ver / 5.0) + 0.25 * (self_r / 5.0)) if ver > 0 else (self_r / 5.0) * 0.65
                req_scores.append(eff)
                matched_required.append(
                    {
                        "skill": rs,
                        "verified_level": ver,
                        "confidence": conf,
                        "evidence_count": found.get("evidence_count", 0),
                        "status": "verified" if ver > 0 and conf >= 0.45 else "self_reported",
                    }
                )
            else:
                missing_required.append(rs)
                req_scores.append(0.0)

        matched_pref: list[str] = []
        for ps in pref_skills:
            if _match_skill_name(ps, smap):
                matched_pref.append(ps)

        skill_fit = (sum(req_scores) / len(req_scores)) if req_scores else 0.75
        pref_bonus = 0.12 * (len(matched_pref) / max(1, len(pref_skills))) if pref_skills else 0.05

        # Experience & compensation & eligibility alignment
        min_exp = float(opp["min_experience_years"])
        exp_gap = max(0.0, min_exp - exp_years)
        exp_fit = 1.0 if exp_gap == 0 else max(0.35, 1.0 - exp_gap * 0.22)

        type_match = 1.0 if (not looking_for or opp["opportunity_type"] in looking_for or (opp["remote_policy"] == "remote" and "remote" in looking_for)) else 0.62
        sal_fit = 1.0 if opp["salary_max"] >= min_sal else max(0.45, opp["salary_max"] / max(min_sal, 1))
        loc_fit = 1.0 if (opp["remote_policy"] == "remote" or any(opp["location"].lower() in pl or pl in opp["location"].lower() for pl in pref_locs) or emp_prefs.get("open_to_relocation", False)) else 0.60
        domain_fit = 1.0 if any(opp["domain"].lower() in d or d in opp["domain"].lower() for d in interests) else 0.70

        preference_fit = 0.30 * type_match + 0.25 * sal_fit + 0.25 * loc_fit + 0.20 * domain_fit
        total_score = min(0.99, 0.56 * min(1.0, skill_fit + pref_bonus) + 0.24 * preference_fit + 0.20 * exp_fit)

        # Explanations & Gap-closing suggestions
        reasons: list[str] = []
        verified_hits = [m for m in matched_required if m["status"] == "verified"]
        if verified_hits:
            reasons.append(
                f"{len(verified_hits)}/{len(req_skills)} required skills backed by verified evidence ("
                + ", ".join(f"{m['skill']} {m['verified_level']}/5" for m in verified_hits[:3])
                + ")."
            )
        if matched_pref:
            reasons.append(f"Bonus match on preferred skills: {', '.join(matched_pref)}.")
        if opp["remote_policy"] == "remote" and "remote" in looking_for:
            reasons.append("Matches your remote-work preference.")
        if opp["international_eligible"]:
            reasons.append("Open to international candidates.")

        gaps: list[str] = []
        for mr in missing_required:
            gaps.append(f"Missing required skill: {mr}")
        unverified_hits = [m["skill"] for m in matched_required if m["status"] != "verified"]
        if unverified_hits:
            gaps.append(f"Needs evidence verification for: {', '.join(unverified_hits)}")
        if exp_gap > 0:
            gaps.append(f"Requires {min_exp:.1f}+ yrs experience (profile shows {exp_years:.1f} yrs); strong project evidence can offset this.")

        upskill_hackathons: list[dict[str, str]] = []
        if missing_required:
            mr_lower = {m.lower() for m in missing_required}
            for h in hackathons:
                h_skills = {s.lower() for s in jloads(h["desired_skills_json"], [])}
                overlap = mr_lower & h_skills
                if overlap:
                    upskill_hackathons.append({"hackathon_id": h["id"], "title": h["title"], "bridges_skills": sorted(overlap)})

        results.append(
            {
                "opportunity": {
                    "id": opp["id"],
                    "org_name": opp["org_name"],
                    "title": opp["title"],
                    "opportunity_type": opp["opportunity_type"],
                    "location": opp["location"],
                    "remote_policy": opp["remote_policy"],
                    "international_eligible": bool(opp["international_eligible"]),
                    "salary_min": opp["salary_min"],
                    "salary_max": opp["salary_max"],
                    "currency": opp["currency"],
                    "domain": opp["domain"],
                    "required_skills": req_skills,
                    "preferred_skills": pref_skills,
                    "min_experience_years": min_exp,
                    "description": opp["description"],
                },
                "match_score": round(total_score * 100, 1),
                "breakdown": {
                    "verified_skill_fit": round(min(1.0, skill_fit + pref_bonus) * 100, 1),
                    "preference_fit": round(preference_fit * 100, 1),
                    "experience_fit": round(exp_fit * 100, 1),
                },
                "matched_skills": matched_required,
                "matched_preferred": matched_pref,
                "missing_qualifications": gaps,
                "why_it_matches": reasons,
                "upskilling_suggestions": upskill_hackathons[:2],
            }
        )

    results.sort(key=lambda x: x["match_score"], reverse=True)
    return results


def discover_teams_for_recruiter(
    conn,
    required_skills: list[str] | None = None,
    required_tracks: list[str] | None = None,
    domain: str | None = None,
    blind_mode: bool = False,
) -> list[dict[str, Any]]:
    """Rank established teams for whole-team recruitment with evidence & collective capability breakdowns."""
    teams = conn.execute("SELECT * FROM teams").fetchall()
    req_skills_l = [s.strip().lower() for s in (required_skills or []) if s.strip()]
    req_tracks_l = [t.strip().lower() for t in (required_tracks or []) if t.strip()]

    ranked: list[dict[str, Any]] = []
    for t in teams:
        member_rows = conn.execute(
            """
            SELECT u.*, tm.role_in_team
            FROM team_members tm
            JOIN users u ON u.id = tm.user_id
            WHERE tm.team_id = ?
            """,
            (t["id"],),
        ).fetchall()

        all_skills: dict[str, dict[str, Any]] = {}
        member_tracks: set[str] = set()
        members_summary: list[dict[str, Any]] = []
        consent_ready_count = 0

        for idx, m in enumerate(member_rows):
            skills = jloads(m["skills_json"], [])
            emp = jloads(m["employment_prefs_json"], {})
            if emp.get("open_to_whole_team_hiring", True):
                consent_ready_count += 1
            for s in skills:
                member_tracks.add(s.get("track", "backend").lower())
                key = s["name"].strip().lower()
                prev = all_skills.get(key)
                if not prev or float(s.get("verified_level", 0)) > float(prev.get("verified_level", 0)):
                    all_skills[key] = s

            members_summary.append(
                {
                    "user_id": m["id"],
                    "name": f"Member-{chr(65 + idx)}" if blind_mode else m["name"],
                    "role_in_team": m["role_in_team"],
                    "headline": m["headline"],
                    "collaboration_score": m["collaboration_score"],
                    "open_to_team_hiring": emp.get("open_to_whole_team_hiring", True),
                }
            )

        # Skill coverage
        covered_skills: list[dict[str, Any]] = []
        missing_skills: list[str] = []
        if req_skills_l:
            for rs in req_skills_l:
                hit = _match_skill_name(rs, all_skills)
                if hit:
                    covered_skills.append(
                        {
                            "skill": rs,
                            "best_verified_level": hit.get("verified_level", 0),
                            "confidence": hit.get("confidence", 0),
                        }
                    )
                else:
                    missing_skills.append(rs)
            skill_cov = len(covered_skills) / len(req_skills_l)
        else:
            skill_cov = min(1.0, len(all_skills) / 8.0)

        if req_tracks_l:
            track_cov = sum(1 for rt in req_tracks_l if rt in member_tracks) / len(req_tracks_l)
        else:
            track_cov = min(1.0, len(member_tracks) / 4.0)

        submissions = conn.execute("SELECT * FROM project_submissions WHERE team_id = ?", (t["id"],)).fetchall()
        avg_repro = (
            sum(float(s["reproducibility_score"]) for s in submissions) / len(submissions)
            if submissions
            else 0.80
        )

        domain_match = 1.0 if (not domain or domain.lower() in t["project_summary"].lower() or domain.lower() in t["tagline"].lower()) else 0.72
        team_fit = (
            0.35 * skill_cov
            + 0.25 * track_cov
            + 0.20 * float(t["collaboration_score"])
            + 0.12 * float(t["delivery_score"])
            + 0.08 * domain_match
        )

        ranked.append(
            {
                "team_id": t["id"],
                "name": f"Cohort-{t['id'][-4:].upper()}" if blind_mode else t["name"],
                "tagline": t["tagline"],
                "project_title": t["project_title"],
                "project_summary": t["project_summary"],
                "project_type": t["project_type"],
                "availability_status": t["availability_status"],
                "match_score": round(team_fit * 100, 1),
                "collective_skill_coverage_pct": round(skill_cov * 100, 1),
                "track_coverage_pct": round(track_cov * 100, 1),
                "collaboration_score": t["collaboration_score"],
                "delivery_score": t["delivery_score"],
                "avg_reproducibility_score": round(avg_repro, 2),
                "submissions_count": len(submissions),
                "consent_ready_members": f"{consent_ready_count}/{len(member_rows)}",
                "covered_skills": covered_skills,
                "missing_skills": missing_skills,
                "collective_skills": jloads(t["collective_skills_json"], []),
                "members": members_summary,
                "github_repo": None if blind_mode else t["github_repo"],
                "demo_url": t["demo_url"],
                "blind_mode": blind_mode,
            }
        )

    ranked.sort(key=lambda x: x["match_score"], reverse=True)
    return ranked


def recommend_hackathons_for_team(conn, team_id: str) -> list[dict[str, Any]]:
    """Recommend platform/sponsored/external hackathons & problem statements tailored to a team's collective capabilities."""
    team = conn.execute("SELECT * FROM teams WHERE id = ?", (team_id,)).fetchone()
    if not team:
        raise ValueError(f"Team '{team_id}' not found")

    member_rows = conn.execute(
        """
        SELECT u.* FROM team_members tm
        JOIN users u ON u.id = tm.user_id
        WHERE tm.team_id = ?
        """,
        (team_id,),
    ).fetchall()

    team_skills: set[str] = set()
    team_tracks: set[str] = set()
    team_interests: set[str] = set()
    for m in member_rows:
        for s in jloads(m["skills_json"], []):
            team_skills.add(s["name"].strip().lower())
            team_tracks.add(s.get("track", "backend").lower())
        for d in jloads(m["domain_interests_json"], []):
            team_interests.add(d.strip().lower())

    hacks = conn.execute("SELECT * FROM hackathons WHERE status = 'open'").fetchall()
    recs: list[dict[str, Any]] = []
    for h in hacks:
        req_tracks = [x.lower() for x in jloads(h["required_tracks_json"], [])]
        des_skills = [x.lower() for x in jloads(h["desired_skills_json"], [])]
        track_fit = sum(1 for rt in req_tracks if rt in team_tracks) / max(1, len(req_tracks))
        skill_fit = sum(1 for ds in des_skills if any(ds in ts or ts in ds for ts in team_skills)) / max(1, len(des_skills))
        domain_fit = 1.0 if any(h["domain"].lower() in di or di in h["domain"].lower() for di in team_interests) else 0.55
        score = 0.45 * track_fit + 0.35 * skill_fit + 0.20 * domain_fit

        recs.append(
            {
                "hackathon": {
                    "id": h["id"],
                    "title": h["title"],
                    "organizer": h["organizer"],
                    "sponsor": h["sponsor"],
                    "kind": h["kind"],
                    "domain": h["domain"],
                    "description": h["description"],
                    "problem_statement": h["problem_statement"],
                    "required_tracks": jloads(h["required_tracks_json"], []),
                    "desired_skills": jloads(h["desired_skills_json"], []),
                    "prize_pool": h["prize_pool"],
                    "deadline": h["deadline"],
                    "is_external": bool(h["is_external"]),
                    "external_url": h["external_url"],
                },
                "fit_score": round(score * 100, 1),
                "matched_tracks": [rt for rt in req_tracks if rt in team_tracks],
                "matched_skills": [ds for ds in des_skills if any(ds in ts or ts in ds for ts in team_skills)],
                "reason": f"Matches {int(track_fit*100)}% of track roles and {int(skill_fit*100)}% of desired technical/product skills for team {team['name']}.",
            }
        )

    recs.sort(key=lambda x: x["fit_score"], reverse=True)
    return recs
