import tempfile
import unittest
from pathlib import Path

from backend.app import database
from backend.app.main import app, health
from backend.app.models import (
    ApplicationCreate,
    ConsentUpdate,
    DisputeResolve,
    RepoVerificationRequest,
    TeamFormationRequest,
    TeamOfferCreate,
)
from backend.app.routers import governance, hackathons, recruitment, teams, users, verification
from backend.app.seed import seed_database_if_empty


class CohertiaApiTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_dir = tempfile.TemporaryDirectory()
        cls.test_db = Path(cls.tmp_dir.name) / "test_cohertia.db"
        database.DB_PATH = cls.test_db
        database.init_db(cls.test_db)
        seed_database_if_empty(cls.test_db)

    @classmethod
    def tearDownClass(cls):
        cls.tmp_dir.cleanup()

    def test_01_health_routes_and_seeded_ecosystem(self):
        h = health()
        self.assertEqual(h["status"], "ok")
        self.assertEqual(h["platform"], "cohertia")

        route_paths = {r.path for r in app.routes}
        self.assertIn("/api/teams/form", route_paths)
        self.assertIn("/api/verification/analyze", route_paths)
        self.assertIn("/api/recruitment/team-offers/{offer_id}/consent", route_paths)

        gov = governance.get_governance_overview()
        self.assertGreaterEqual(gov["metrics"]["builders"], 12)
        self.assertGreaterEqual(gov["metrics"]["active_teams"], 3)
        self.assertGreaterEqual(gov["metrics"]["open_human_reviews"], 1)

    def test_02_team_formation_prioritizes_complementarity(self):
        data = teams.run_team_formation(
            TeamFormationRequest(
                target_hackathon_id="hck_grid",
                team_size=4,
                num_recommendations=3,
                anchor_user_id="usr_aarav",
            )
        )
        self.assertEqual(len(data["recommendations"]), 3)
        top = data["recommendations"][0]
        self.assertGreater(top["overall_score"], 75.0)
        member_ids = {m["user_id"] for m in top["members"]}
        self.assertIn("usr_aarav", member_ids)
        owners = {v["primary_owner_id"] for v in top["track_coverage"].values()}
        self.assertGreaterEqual(len(owners), 3)

    def test_03_verification_detects_commit_spam_and_rewards_non_coding(self):
        spam_data = verification.run_verification(
            RepoVerificationRequest(
                user_id="usr_devon",
                skill_name="Node.js",
                artifact_url="https://github.com/devon-fast/spam-repo",
                title="60 micro-commits repo",
                is_non_coding=False,
                commit_count=60,
                lines_changed=180,
                pr_reviews_given=0,
                test_coverage_pct=10.0,
                burst_commit_ratio=0.78,
                boilerplate_similarity=0.65,
                doc_quality_score=0.3,
            )
        )
        self.assertEqual(spam_data["status"], "flagged")
        flag_codes = {f["code"] for f in spam_data["anomaly_flags"]}
        self.assertIn("commit_count_inflation", flag_codes)
        self.assertIn("high_boilerplate_or_plagiarism", flag_codes)

        nc_data = verification.run_verification(
            RepoVerificationRequest(
                user_id="usr_amara",
                skill_name="Product Strategy",
                artifact_url="https://cohertia.app/artifacts/clinic-spec",
                title="Clinician Field Study & Triage Spec",
                is_non_coding=True,
                pr_reviews_given=4,
                doc_quality_score=0.92,
                assessment_score=90.0,
            )
        )
        self.assertEqual(nc_data["status"], "verified")
        self.assertGreaterEqual(nc_data["quality_score"], 4.0)

        # Verify dynamic profile evolution updated Amara's skills
        amara = users.get_user("usr_amara", viewer_mode="owner", blind_mode=False)
        prod_skill = next(s for s in amara["skills"] if s["name"] == "Product Strategy")
        self.assertGreaterEqual(prod_skill["verified_level"], 4.0)

    def test_04_dispute_and_human_review_workflow(self):
        disputes = verification.list_disputes()
        self.assertGreaterEqual(len(disputes), 1)
        pending = next(d for d in disputes if d["status"] == "pending_review")

        res_data = verification.resolve_dispute_endpoint(
            pending["id"],
            DisputeResolve(
                resolution="adjusted_score",
                reviewer_notes="Verified custom logic in feature/offline-sync PR #4; adjusted score accordingly.",
                new_quality_score=3.6,
                new_confidence=0.78,
            ),
        )
        self.assertEqual(res_data["evidence_status"], "verified")
        self.assertEqual(res_data["quality_score"], 3.6)

    def test_05_job_matching_explains_fit_and_gaps(self):
        matches = recruitment.get_job_matches("usr_priya")
        self.assertGreater(len(matches), 0)
        top = matches[0]
        self.assertIn("why_it_matches", top)
        self.assertIn("missing_qualifications", top)
        self.assertIn("breakdown", top)

        app_res = recruitment.create_application(
            ApplicationCreate(
                opportunity_id=top["opportunity"]["id"],
                applicant_type="individual",
                user_id="usr_priya",
                cover_note="Evidence-backed application",
            )
        )
        self.assertEqual(app_res["status"], "submitted")

    def test_06_whole_team_recruitment_and_consent_gate(self):
        teams_found = recruitment.discover_teams(
            required_skills="Python,PyTorch,React",
            required_tracks=None,
            domain=None,
            blind_mode=True,
        )
        self.assertGreater(len(teams_found), 0)
        self.assertTrue(teams_found[0]["blind_mode"])
        self.assertTrue(teams_found[0]["name"].startswith("Cohort-"))

        c1 = recruitment.respond_team_offer_consent(
            "off_pilot1", ConsentUpdate(user_id="usr_maya", decision="approved")
        )
        self.assertEqual(c1["status"], "awaiting_member_consent")

        c2 = recruitment.respond_team_offer_consent(
            "off_pilot1", ConsentUpdate(user_id="usr_tunde", decision="approved")
        )
        self.assertEqual(c2["status"], "all_members_consented")

        # Also test creating a fresh consent-gated whole-team offer
        new_offer = recruitment.create_team_offer(
            TeamOfferCreate(
                org_name="VeriStack AI",
                title="Founding Guardrails Pod",
                engagement_type="startup_hiring",
                team_id="tm_aegis",
                compensation="$450k Team Package",
                message="Impressive reproducibility & security track record.",
            )
        )
        self.assertEqual(new_offer["status"], "awaiting_member_consent")

    def test_07_workspace_and_hackathon_recommendations(self):
        recs = hackathons.recommend_for_team("tm_verigrid")
        self.assertGreater(len(recs), 0)
        self.assertIn("fit_score", recs[0])

        ws = teams.get_team_workspace("tm_verigrid")
        self.assertGreater(len(ws["tasks"]), 0)
        self.assertGreater(len(ws["messages"]), 0)
        self.assertGreater(len(ws["submissions"]), 0)


if __name__ == "__main__":
    unittest.main()
