from __future__ import annotations

from datetime import datetime, timezone
import uuid
from typing import Any

from backend.app.database import jdumps, jloads
from .prototype_models import DisputeCreate, DisputeResolve, RepoVerificationRequest
from .prototype_profile_evolution import recompute_user_profile


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def analyze_and_verify_contribution(conn, req: RepoVerificationRequest) -> dict[str, Any]:
    """
    Evaluate coding or non-coding artifact quality, detect fraud/gaming patterns,
    compute evidence-backed quality score & confidence, and update the user's dynamic profile.
    """
    user_row = conn.execute("SELECT * FROM users WHERE id = ?", (req.user_id,)).fetchone()
    if not user_row:
        raise ValueError(f"User '{req.user_id}' not found")

    skills = jloads(user_row["skills_json"], [])
    matching_skill = next((s for s in skills if s["name"].lower() == req.skill_name.lower()), None)
    self_rating = float(matching_skill["self_rating"]) if matching_skill else 3.0

    anomaly_flags: list[dict[str, str]] = []

    if req.is_non_coding:
        # Non-coding parity: assesses documentation, architecture/UX/research depth, review impact
        base_quality = (
            1.8
            + 1.9 * req.doc_quality_score
            + min(0.9, req.pr_reviews_given * 0.22)
            + (0.4 if req.assessment_score and req.assessment_score >= 75 else 0.0)
        )
        confidence = min(0.92, 0.48 + 0.30 * req.doc_quality_score + min(0.14, req.pr_reviews_given * 0.04))
    else:
        avg_lines = req.lines_changed / max(req.commit_count, 1)

        # Anti-gaming check 1: Commit inflation (many tiny commits, e.g. whitespace/spam)
        if req.commit_count >= 35 and avg_lines < 6.0:
            anomaly_flags.append(
                {
                    "code": "commit_count_inflation",
                    "severity": "high",
                    "detail": f"{req.commit_count} commits averaging only {avg_lines:.1f} lines/commit — commit volume does not reflect substantive engineering.",
                }
            )

        # Anti-gaming check 2: Deadline burst activity
        if req.burst_commit_ratio >= 0.65:
            anomaly_flags.append(
                {
                    "code": "deadline_burst_activity",
                    "severity": "medium",
                    "detail": f"{int(req.burst_commit_ratio * 100)}% of changes landed in a single compressed burst window.",
                }
            )

        # Anti-gaming check 3: Boilerplate / plagiarism similarity
        if req.boilerplate_similarity >= 0.55:
            anomaly_flags.append(
                {
                    "code": "high_boilerplate_or_plagiarism",
                    "severity": "high",
                    "detail": f"{int(req.boilerplate_similarity * 100)}% structural overlap with external templates/boilerplate without attribution.",
                }
            )

        # Substantive quality score (intentionally independent of raw commit count)
        substantive_volume = min(1.0, req.lines_changed / 500.0)
        test_factor = req.test_coverage_pct / 100.0
        review_factor = min(1.0, req.pr_reviews_given / 4.0)
        assessment_factor = (req.assessment_score / 100.0) if req.assessment_score is not None else 0.70

        raw_quality = 5.0 * (
            0.25 * substantive_volume
            + 0.25 * test_factor
            + 0.20 * req.doc_quality_score
            + 0.15 * review_factor
            + 0.15 * assessment_factor
        )

        # Apply anomaly penalties
        penalty = 0.0
        for flag in anomaly_flags:
            penalty += 1.15 if flag["severity"] == "high" else 0.45

        base_quality = max(0.8, min(5.0, raw_quality - penalty))

        # Check 4: Unsubstantiated expert claim
        if self_rating >= 4.5 and base_quality < 2.8:
            anomaly_flags.append(
                {
                    "code": "unsubstantiated_self_claim",
                    "severity": "medium",
                    "detail": f"Self-reported {self_rating:.1f}/5.0 proficiency diverges significantly from observed artifact score ({base_quality:.2f}/5.0).",
                }
            )

        high_flags = sum(1 for f in anomaly_flags if f["severity"] == "high")
        confidence = max(
            0.20,
            min(
                0.96,
                0.52
                + 0.18 * test_factor
                + 0.14 * req.doc_quality_score
                + (0.10 if req.assessment_score is not None else 0.0)
                - 0.24 * high_flags
                - 0.10 * (len(anomaly_flags) - high_flags),
            ),
        )

    quality_score = round(min(5.0, max(0.5, base_quality)), 2)
    confidence = round(confidence, 2)
    status = "flagged" if any(f["severity"] == "high" for f in anomaly_flags) else "verified"

    ev_id = f"ev_{uuid.uuid4().hex[:10]}"
    metrics = {
        "commit_count": req.commit_count,
        "lines_changed": req.lines_changed,
        "pr_reviews_given": req.pr_reviews_given,
        "test_coverage_pct": req.test_coverage_pct,
        "burst_commit_ratio": req.burst_commit_ratio,
        "boilerplate_similarity": req.boilerplate_similarity,
        "doc_quality_score": req.doc_quality_score,
        "assessment_score": req.assessment_score,
    }

    now = _now_iso()
    conn.execute(
        """
        INSERT INTO skill_evidence (
            id, user_id, skill_name, source_type, title, description, artifact_url,
            is_non_coding, metrics_json, quality_score, confidence, anomaly_flags_json, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ev_id,
            req.user_id,
            req.skill_name,
            "non_coding_artifact" if req.is_non_coding else "github_analysis",
            req.title,
            req.description or f"Evidence evaluation for {req.skill_name}",
            req.artifact_url,
            1 if req.is_non_coding else 0,
            jdumps(metrics),
            quality_score,
            confidence,
            jdumps(anomaly_flags),
            status,
            now,
        ),
    )

    conn.execute(
        """
        INSERT INTO audit_logs (id, event_type, actor, target_id, summary, details_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            f"aud_{uuid.uuid4().hex[:10]}",
            "skill_verification",
            "verification_engine",
            ev_id,
            f"Evaluated '{req.skill_name}' for {user_row['name']}: score {quality_score}/5 (confidence {confidence}, status={status})",
            jdumps({"flags": anomaly_flags, "metrics": metrics}),
            now,
        ),
    )

    updated_profile = recompute_user_profile(conn, req.user_id)

    return {
        "evidence_id": ev_id,
        "user_id": req.user_id,
        "skill_name": req.skill_name,
        "quality_score": quality_score,
        "confidence": confidence,
        "status": status,
        "is_non_coding": req.is_non_coding,
        "anomaly_flags": anomaly_flags,
        "metrics": metrics,
        "profile_updated": True,
        "updated_skills": updated_profile["skills"],
    }


def create_dispute(conn, req: DisputeCreate) -> dict[str, Any]:
    ev = conn.execute("SELECT * FROM skill_evidence WHERE id = ?", (req.evidence_id,)).fetchone()
    if not ev:
        raise ValueError("Evidence record not found")

    dispute_id = f"dsp_{uuid.uuid4().hex[:10]}"
    now = _now_iso()
    conn.execute(
        """
        INSERT INTO assessment_disputes (id, evidence_id, user_id, reason, supporting_context, status, created_at)
        VALUES (?, ?, ?, ?, ?, 'pending_review', ?)
        """,
        (dispute_id, req.evidence_id, req.user_id, req.reason, req.supporting_context, now),
    )
    conn.execute("UPDATE skill_evidence SET status = 'under_review' WHERE id = ?", (req.evidence_id,))
    conn.execute(
        """
        INSERT INTO audit_logs (id, event_type, actor, target_id, summary, details_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            f"aud_{uuid.uuid4().hex[:10]}",
            "dispute_opened",
            req.user_id,
            dispute_id,
            f"Human review requested for evidence {req.evidence_id}",
            jdumps({"reason": req.reason}),
            now,
        ),
    )
    return {
        "id": dispute_id,
        "evidence_id": req.evidence_id,
        "user_id": req.user_id,
        "reason": req.reason,
        "supporting_context": req.supporting_context,
        "status": "pending_review",
        "created_at": now,
    }


def resolve_dispute(conn, dispute_id: str, req: DisputeResolve) -> dict[str, Any]:
    dsp = conn.execute("SELECT * FROM assessment_disputes WHERE id = ?", (dispute_id,)).fetchone()
    if not dsp:
        raise ValueError("Dispute not found")

    ev = conn.execute("SELECT * FROM skill_evidence WHERE id = ?", (dsp["evidence_id"],)).fetchone()
    if not ev:
        raise ValueError("Underlying evidence not found")

    now = _now_iso()
    new_ev_status = "verified" if req.resolution in ("upheld_verified", "adjusted_score") else "flagged_confirmed"
    new_score = req.new_quality_score if req.new_quality_score is not None else ev["quality_score"]
    new_conf = req.new_confidence if req.new_confidence is not None else (max(ev["confidence"], 0.78) if new_ev_status == "verified" else ev["confidence"])

    conn.execute(
        "UPDATE skill_evidence SET status = ?, quality_score = ?, confidence = ? WHERE id = ?",
        (new_ev_status, new_score, new_conf, ev["id"]),
    )
    conn.execute(
        """
        UPDATE assessment_disputes
        SET status = 'resolved', reviewer_notes = ?, resolution = ?, resolved_at = ?
        WHERE id = ?
        """,
        (req.reviewer_notes, req.resolution, now, dispute_id),
    )
    conn.execute(
        """
        INSERT INTO audit_logs (id, event_type, actor, target_id, summary, details_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            f"aud_{uuid.uuid4().hex[:10]}",
            "dispute_resolved",
            "human_reviewer",
            dispute_id,
            f"Human review resolved dispute {dispute_id} as {req.resolution} (evidence={new_ev_status})",
            jdumps({"reviewer_notes": req.reviewer_notes, "new_score": new_score, "new_confidence": new_conf}),
            now,
        ),
    )

    recompute_user_profile(conn, dsp["user_id"])

    return {
        "dispute_id": dispute_id,
        "evidence_id": ev["id"],
        "resolution": req.resolution,
        "evidence_status": new_ev_status,
        "quality_score": new_score,
        "confidence": new_conf,
        "reviewer_notes": req.reviewer_notes,
        "resolved_at": now,
    }
