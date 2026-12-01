from __future__ import annotations

from fastapi import APIRouter

from backend.app.database import db_session, jloads

router = APIRouter(prefix="/api/governance", tags=["governance"])


@router.get("/overview")
def get_governance_overview():
    with db_session() as conn:
        users_cnt = conn.execute("SELECT COUNT(*) as c FROM users").fetchone()["c"]
        teams_cnt = conn.execute("SELECT COUNT(*) as c FROM teams").fetchone()["c"]
        hacks_cnt = conn.execute("SELECT COUNT(*) as c FROM hackathons").fetchone()["c"]
        ev_cnt = conn.execute("SELECT COUNT(*) as c FROM skill_evidence").fetchone()["c"]
        verified_ev = conn.execute("SELECT COUNT(*) as c FROM skill_evidence WHERE status = 'verified'").fetchone()["c"]
        flagged_ev = conn.execute("SELECT COUNT(*) as c FROM skill_evidence WHERE status IN ('flagged', 'under_review', 'flagged_confirmed')").fetchone()["c"]
        disputes_open = conn.execute("SELECT COUNT(*) as c FROM assessment_disputes WHERE status = 'pending_review'").fetchone()["c"]
        opps_cnt = conn.execute("SELECT COUNT(*) as c FROM opportunities").fetchone()["c"]
        offers_cnt = conn.execute("SELECT COUNT(*) as c FROM team_recruitment_offers").fetchone()["c"]

        audit_rows = conn.execute("SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT 25").fetchall()

        return {
            "metrics": {
                "builders": users_cnt,
                "active_teams": teams_cnt,
                "hackathons_and_challenges": hacks_cnt,
                "total_evidence_records": ev_cnt,
                "verified_evidence": verified_ev,
                "flagged_or_under_review": flagged_ev,
                "open_human_reviews": disputes_open,
                "open_opportunities": opps_cnt,
                "whole_team_offers": offers_cnt,
            },
            "responsible_ai_principles": [
                {
                    "principle": "Evidence-Backed Confidence",
                    "detail": "Every verified skill level includes supporting artifact links, quantitative metrics, and an explicit 0-1 confidence score; unverified claims are clearly labeled.",
                },
                {
                    "principle": "Commit-Spam & Gaming Resistance",
                    "detail": "Verification ignores raw commit count in favor of substantive diffs, test coverage, PR reviews, documentation quality, and anomaly checks.",
                },
                {
                    "principle": "Non-Coding Contribution Parity",
                    "detail": "UX research, product architecture, QA reproducibility, and pitch strategy are weighted alongside engineering contributions.",
                },
                {
                    "principle": "Blind-Credential Recruiter Mode",
                    "detail": "Employers can evaluate candidates and teams purely on verified skills and collaboration evidence with identity/location redacted.",
                },
                {
                    "principle": "Consent-Gated Whole-Team Offers",
                    "detail": "Whole-team recruitment proposals require explicit approval from every individual team member before advancing.",
                },
                {
                    "principle": "Human-in-the-Loop Dispute Resolution",
                    "detail": "Any flagged or disputed automated assessment can be contested and reviewed by a human moderator with full audit logging.",
                },
            ],
            "audit_logs": [
                {
                    "id": a["id"],
                    "event_type": a["event_type"],
                    "actor": a["actor"],
                    "target_id": a["target_id"],
                    "summary": a["summary"],
                    "details": jloads(a["details_json"], {}),
                    "created_at": a["created_at"],
                }
                for a in audit_rows
            ],
        }
