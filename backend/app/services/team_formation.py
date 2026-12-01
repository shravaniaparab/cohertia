from __future__ import annotations

import itertools
import math
from typing import Any
import numpy as np

from ..database import jloads
from ..models import TeamFormationRequest

STANDARD_TRACKS = [
    "backend",
    "frontend",
    "ai_ml",
    "product_design",
    "devops_security",
    "leadership_ops",
]

COMM_COMPAT = {
    ("async_structured", "async_structured"): 0.95,
    ("sync_collaborative", "sync_collaborative"): 0.95,
    ("balanced", "balanced"): 0.92,
    ("balanced", "async_structured"): 0.85,
    ("balanced", "sync_collaborative"): 0.85,
    ("async_structured", "sync_collaborative"): 0.55,
}


def _parse_window_utc(active_window: str, tz_offset: float) -> set[int]:
    """Return UTC quarter-hour slots whose midpoint is in the user's local window."""
    try:
        start, end = [int(h) * 60 + int(m) for h, m in (part.split(":") for part in active_window.split("-"))]
    except ValueError:
        return set()
    duration = (end - start) % 1440
    offset = round(tz_offset * 60)
    return {slot for slot in range(96) if (slot * 15 + 7 + offset - start) % 1440 < duration}


def _effective_skill_score(skill: dict[str, Any]) -> float:
    """Blend verified ability (weighted by confidence) and self-rating, scaled 0..1."""
    self_norm = float(skill.get("self_rating", 3.0)) / 5.0
    ver_level = float(skill.get("verified_level", 0.0)) / 5.0
    conf = float(skill.get("confidence", 0.0))
    if ver_level > 0 and conf > 0:
        # Verified ability dominates as confidence increases
        blended = (0.25 + 0.55 * conf) * ver_level + (0.75 - 0.55 * conf) * self_norm
        return min(1.0, max(0.0, blended))
    # Unverified skills are capped slightly to reward verified evidence
    return min(0.76, self_norm * 0.78)


def _user_track_vector(user: dict[str, Any], tracks: list[str]) -> dict[str, float]:
    vec = {t: 0.0 for t in tracks}
    for s in user["skills"]:
        track = s.get("track", "backend")
        eff = _effective_skill_score(s)
        if track in vec:
            vec[track] = max(vec[track], eff)
    return vec


def _user_skill_map(user: dict[str, Any]) -> dict[str, float]:
    return {s["name"].strip().lower(): _effective_skill_score(s) for s in user["skills"]}


def _score_candidate_team(
    members: list[dict[str, Any]],
    req: TeamFormationRequest,
    collab_edges: dict[tuple[str, str], float],
) -> dict[str, Any]:
    tracks = req.required_tracks or ["backend", "frontend", "ai_ml", "product_design"]
    k = len(members)

    # 1. Skill Complementarity & Coverage
    track_matrix = np.zeros((k, len(tracks)), dtype=float)
    member_primary_tracks: list[str] = []
    for idx, m in enumerate(members):
        tv = _user_track_vector(m, tracks)
        for j, t in enumerate(tracks):
            track_matrix[idx, j] = tv[t]
        best_j = int(np.argmax(track_matrix[idx]))
        member_primary_tracks.append(tracks[best_j] if track_matrix[idx, best_j] else "general")

    track_coverage: dict[str, dict[str, Any]] = {}
    covered_scores: list[float] = []
    for j, t in enumerate(tracks):
        col = track_matrix[:, j]
        best_idx = int(np.argmax(col))
        best_val = float(col[best_idx])
        # Diminishing returns backup from second strongest member
        sorted_col = np.sort(col)[::-1]
        backup = float(sorted_col[1]) * 0.25 if len(sorted_col) > 1 else 0.0
        combined = min(1.0, best_val + backup * (1.0 - best_val))
        covered_scores.append(combined)
        track_coverage[t] = {
            "coverage": round(combined, 3),
            "primary_owner_id": members[best_idx]["id"],
            "primary_owner_name": members[best_idx]["name"],
            "primary_strength": round(best_val, 3),
        }

    mean_track_cov = float(np.mean(covered_scores)) if covered_scores else 0.75
    min_track_cov = float(np.min(covered_scores)) if covered_scores else 0.5
    # Penalize extreme imbalance where a required track is missing (<0.35)
    coverage_score = 0.72 * mean_track_cov + 0.28 * min_track_cov

    # Redundancy penalty if multiple people share same primary track while others are weak
    unique_primary_tracks = len(set(member_primary_tracks))
    diversity_ratio = unique_primary_tracks / max(1, min(k, len(tracks)))
    redundancy_factor = 0.85 + 0.15 * diversity_ratio

    # Desired skills coverage
    desired = [d.strip().lower() for d in req.desired_skills if d.strip()]
    matched_desired: list[str] = []
    missing_desired: list[str] = []
    if desired:
        skill_scores = []
        for ds in desired:
            best = 0.0
            for m in members:
                smap = _user_skill_map(m)
                for sname, sval in smap.items():
                    if ds in sname or sname in ds:
                        best = max(best, sval)
            if best >= 0.45:
                matched_desired.append(ds)
            else:
                missing_desired.append(ds)
            skill_scores.append(best)
        desired_cov = float(np.mean(skill_scores))
        complementarity_score = min(1.0, (0.70 * coverage_score + 0.30 * desired_cov) * redundancy_factor)
    else:
        complementarity_score = min(1.0, coverage_score * redundancy_factor)

    # 2. Personal & Professional Compatibility
    comm_pairs: list[float] = []
    interest_pairs: list[float] = []
    work_pairs: list[float] = []
    prior_edges: list[dict[str, Any]] = []
    edge_bonus = 0.0

    for i in range(k):
        for j in range(i + 1, k):
            u1, u2 = members[i], members[j]
            c1, c2 = u1["communication_style"], u2["communication_style"]
            comm_pairs.append(COMM_COMPAT.get((c1, c2), COMM_COMPAT.get((c2, c1), 0.78)))

            same_goal = u1["goal"] == u2["goal"] or "flexible" in (u1["goal"], u2["goal"])
            same_collaboration = u1["collaboration_preference"] == u2["collaboration_preference"]
            same_style = u1["working_style"] == u2["working_style"]
            work_pairs.append((int(same_goal) + int(same_collaboration) + int(same_style)) / 3)

            i1 = {x.lower() for x in u1["domain_interests"]}
            i2 = {x.lower() for x in u2["domain_interests"]}
            if i1 or i2:
                jacc = len(i1 & i2) / max(1, len(i1 | i2))
                interest_pairs.append(0.45 + 0.55 * jacc)
            else:
                interest_pairs.append(0.65)

            pair_key = tuple(sorted((u1["id"], u2["id"])))
            if pair_key in collab_edges:
                sc = collab_edges[pair_key]
                prior_edges.append({"users": [u1["name"], u2["name"]], "score": round(sc, 2)})
                edge_bonus += (sc - 0.70) * 0.18

    comm_score = float(np.mean(comm_pairs)) if comm_pairs else 0.85
    interest_score = float(np.mean(interest_pairs)) if interest_pairs else 0.70

    # Domain focus alignment bonus
    domain_bonus = 0.0
    if req.domain_focus.strip():
        df = req.domain_focus.strip().lower()
        hits = sum(1 for m in members if any(df in d.lower() or d.lower() in df for d in m["domain_interests"]))
        domain_bonus = 0.10 * (hits / k)

    # Leadership balance
    leads = sum(1 for m in members if m["leadership_preference"] in ("lead", "co_lead"))
    facilitators = sum(1 for m in members if m["leadership_preference"] == "facilitator")
    if leads == 1 or (leads == 2 and k >= 4):
        lead_balance = 1.0
        lead_note = f"Balanced leadership ({leads} lead/co-lead, {facilitators} facilitator)"
    elif leads == 0 and facilitators >= 1:
        lead_balance = 0.85
        lead_note = "Facilitator-led flat team (no formal lead)"
    elif leads == 0:
        lead_balance = 0.62
        lead_note = "Risk: No designated lead or facilitator"
    else:
        lead_balance = max(0.48, 1.0 - 0.18 * (leads - 2))
        lead_note = f"Caution: {leads} lead-oriented members may require role clarity"

    compatibility_score = min(
        1.0,
        max(0.0, 0.27 * comm_score + 0.28 * interest_score + 0.20 * lead_balance + 0.25 * float(np.mean(work_pairs)) + edge_bonus + domain_bonus),
    )

    # 3. Timezone & Availability Overlap
    utc_sets = [_parse_window_utc(m["active_window"], m["timezone_offset"]) for m in members]
    group_overlap = set.intersection(*utc_sets) if utc_sets else set()
    pairwise_overlaps = [len(utc_sets[i] & utc_sets[j]) / 4 for i in range(k) for j in range(i + 1, k)]
    avg_pair_overlap = float(np.mean(pairwise_overlaps)) if pairwise_overlaps else 4.0
    tz_overlap_score = min(1.0, 0.55 * (len(group_overlap) / 12.0) + 0.45 * (avg_pair_overlap / 4.0))

    hours = [m["availability_hours"] for m in members]
    hours_std = float(np.std(hours))
    commitment_score = max(0.45, 1.0 - hours_std / 22.0)
    tz_avail_score = 0.60 * tz_overlap_score + 0.40 * commitment_score

    # 4. Verified Proficiency & Reliability
    verified_ratios: list[float] = []
    reliabilities: list[float] = []
    for m in members:
        skills = m["skills"]
        if skills:
            ver_cnt = sum(1 for s in skills if float(s.get("confidence", 0.0)) >= 0.45)
            verified_ratios.append(ver_cnt / len(skills))
        else:
            verified_ratios.append(0.0)
        reliabilities.append(0.5 * float(m["collaboration_score"]) + 0.5 * float(m["reliability_score"]))

    prof_score = min(1.0, 0.45 * float(np.mean(verified_ratios)) + 0.55 * float(np.mean(reliabilities)))

    # Weighted Multi-Objective Score
    w_sum = (
        req.weight_complementarity
        + req.weight_compatibility
        + req.weight_timezone_availability
        + req.weight_verified_proficiency
    ) or 1.0
    overall = (
        req.weight_complementarity * complementarity_score
        + req.weight_compatibility * compatibility_score
        + req.weight_timezone_availability * tz_avail_score
        + req.weight_verified_proficiency * prof_score
    ) / w_sum

    sorted_utc = sorted(group_overlap)
    overlap_window_str = (
        f"{sorted_utc[0] // 4:02d}:{sorted_utc[0] % 4 * 15:02d}–{(sorted_utc[-1] + 1) // 4 % 24:02d}:{(sorted_utc[-1] + 1) % 4 * 15:02d} UTC" if sorted_utc else "Async handoff (0h full-group overlap)"
    )

    rationale = [
        f"Covers {sum(1 for v in track_coverage.values() if v['coverage'] >= 0.55)}/{len(tracks)} core tracks with distinct primary owners.",
        lead_note,
        f"Shared sync window: {len(group_overlap) / 4:g}h/day ({overlap_window_str}); avg pairwise overlap {avg_pair_overlap:.1f}h/day.",
    ]
    if prior_edges:
        rationale.append(f"Proven collaboration history between {len(prior_edges)} member pair(s).")
    if missing_desired:
        rationale.append(f"Minor gap on requested skills: {', '.join(missing_desired)}.")

    return {
        "overall_score": round(overall * 100, 1),
        "subscores": {
            "complementarity": round(complementarity_score * 100, 1),
            "compatibility": round(compatibility_score * 100, 1),
            "timezone_availability": round(tz_avail_score * 100, 1),
            "verified_proficiency": round(prof_score * 100, 1),
        },
        "members": [
            {
                "user_id": m["id"],
                "name": m["name"],
                "headline": m["headline"],
                "suggested_role": member_primary_tracks[idx],
                "leadership_preference": m["leadership_preference"],
                "timezone_offset": m["timezone_offset"],
                "availability_hours": m["availability_hours"],
                "collaboration_score": m["collaboration_score"],
                "top_skills": [
                    {
                        "name": s["name"],
                        "verified_level": s.get("verified_level", 0),
                        "self_rating": s.get("self_rating", 3),
                        "confidence": s.get("confidence", 0),
                    }
                    for s in sorted(m["skills"], key=_effective_skill_score, reverse=True)[:4]
                ],
            }
            for idx, m in enumerate(members)
        ],
        "track_coverage": track_coverage,
        "matched_desired_skills": matched_desired,
        "missing_desired_skills": missing_desired,
        "utc_overlap_hours": len(group_overlap) / 4,
        "overlap_window_utc": overlap_window_str,
        "prior_collaborations": prior_edges,
        "rationale": rationale,
    }


def _load_users_for_formation(conn, pool_ids: list[str] | None = None) -> list[dict[str, Any]]:
    rows = conn.execute("""SELECT u.*,p.details_json FROM users u LEFT JOIN profile_details p ON p.user_id=u.id""").fetchall()
    users: list[dict[str, Any]] = []
    from datetime import datetime
    from zoneinfo import ZoneInfo

    for r in rows:
        if pool_ids is not None and r["id"] not in pool_ids:
            continue
        details = jloads(r["details_json"])
        timezone = details.get("personal", {}).get("timezone")
        offset = datetime.now(ZoneInfo(timezone)).utcoffset().total_seconds() / 3600 if timezone else r["timezone_offset"]
        users.append(
            {
                "id": r["id"],
                "name": r["name"],
                "headline": r["headline"],
                "timezone_offset": offset,
                "availability_hours": r["availability_hours"],
                "active_window": r["active_window"],
                "communication_style": r["communication_style"],
                "working_style": r["working_style"],
                "leadership_preference": r["leadership_preference"],
                "collaboration_preference": r["collaboration_preference"],
                "goal": details.get("collaboration", {}).get("goal", "flexible"),
                "domain_interests": jloads(r["domain_interests_json"], []),
                "skills": jloads(r["skills_json"], []),
                "collaboration_score": r["collaboration_score"],
                "reliability_score": r["reliability_score"],
            }
        )
    return users


def _load_collab_edges(conn) -> dict[tuple[str, str], float]:
    rows = conn.execute("SELECT user_a, user_b, success_score FROM collaboration_edges").fetchall()
    edges: dict[tuple[str, str], float] = {}
    for r in rows:
        edges[tuple(sorted((r["user_a"], r["user_b"])))] = float(r["success_score"])
    return edges


def form_optimal_teams(conn, req: TeamFormationRequest) -> dict[str, Any]:
    """Run multi-objective combinatorial + diversity-aware team formation."""
    users = _load_users_for_formation(conn, req.candidate_pool_ids)
    if len(users) < req.team_size:
        return {
            "recommendations": [],
            "pool_size": len(users),
            "evaluated_combinations": 0,
            "algorithm": "Multi-Objective Complementarity & Graph Compatibility Solver",
        }

    collab_edges = _load_collab_edges(conn)

    # If target_hackathon_id provided, enrich required_tracks & desired_skills
    if req.target_hackathon_id:
        hack = conn.execute("SELECT * FROM hackathons WHERE id = ?", (req.target_hackathon_id,)).fetchone()
        if hack:
            if not req.desired_skills:
                req.desired_skills = jloads(hack["desired_skills_json"], [])
            hack_tracks = jloads(hack["required_tracks_json"], [])
            if hack_tracks:
                req.required_tracks = hack_tracks
            if not req.domain_focus:
                req.domain_focus = hack["domain"]

    anchor_user = None
    other_users = users
    if req.anchor_user_id:
        for u in users:
            if u["id"] == req.anchor_user_id:
                anchor_user = u
                break
        other_users = [u for u in users if u["id"] != req.anchor_user_id]

    k_choose = req.team_size - (1 if anchor_user else 0)
    total_combos = math.comb(len(other_users), k_choose)

    scored_candidates: list[tuple[float, tuple[str, ...], dict[str, Any]]] = []

    if total_combos <= 1000:
        for combo in itertools.combinations(other_users, k_choose):
            team_list = ([anchor_user] + list(combo)) if anchor_user else list(combo)
            res = _score_candidate_team(team_list, req, collab_edges)
            ids = tuple(sorted(m["id"] for m in team_list))
            scored_candidates.append((res["overall_score"], ids, res))
    else:
        # Scalable greedy + randomized swap local search for large candidate pools
        rng = np.random.default_rng(42)
        seen: set[tuple[str, ...]] = set()
        for _ in range(700):
            chosen_idx = rng.choice(len(other_users), size=k_choose, replace=False)
            team_list = ([anchor_user] + [other_users[i] for i in chosen_idx]) if anchor_user else [other_users[i] for i in chosen_idx]
            ids = tuple(sorted(m["id"] for m in team_list))
            if ids in seen:
                continue
            seen.add(ids)
            res = _score_candidate_team(team_list, req, collab_edges)
            scored_candidates.append((res["overall_score"], ids, res))

    scored_candidates.sort(key=lambda x: x[0], reverse=True)

    # Diversity-aware selection so top-N teams don't overlap identically
    selected: list[dict[str, Any]] = []
    selected_sets: list[set[str]] = []
    for score, ids, res in scored_candidates:
        id_set = set(ids)
        if not selected_sets:
            selected.append(res)
            selected_sets.append(id_set)
        else:
            max_overlap = max(len(id_set & prev) for prev in selected_sets)
            # Allow at most team_size - 2 shared members (or any if anchor forces smaller pool)
            limit = req.team_size - 1 if anchor_user else max(1, req.team_size - 2)
            if max_overlap <= limit:
                selected.append(res)
                selected_sets.append(id_set)
        if len(selected) >= req.num_recommendations:
            break

    # Fallback fill if strict diversity left fewer than requested
    if len(selected) < req.num_recommendations:
        for score, ids, res in scored_candidates:
            if set(ids) not in selected_sets:
                selected.append(res)
                selected_sets.append(set(ids))
            if len(selected) >= req.num_recommendations:
                break

    return {
        "recommendations": selected,
        "pool_size": len(users),
        "evaluated_combinations": len(scored_candidates),
        "algorithm": "Multi-Objective Complementarity, Graph Compatibility & Timezone-Overlap Optimizer",
        "weights_used": {
            "complementarity": req.weight_complementarity,
            "compatibility": req.weight_compatibility,
            "timezone_availability": req.weight_timezone_availability,
            "verified_proficiency": req.weight_verified_proficiency,
        },
    }
