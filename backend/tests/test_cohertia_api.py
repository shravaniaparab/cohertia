import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from fastapi import HTTPException
from fastapi.testclient import TestClient
import httpx

from backend.app import database
from backend.app.auth import timestamp
from backend.app.main import app
from backend.app.services.github_integration import fetch_github_profile_summary
from backend.tests.fixtures.seed import seed_database_if_empty

PASSWORD = "test-only long password"


class CohertiaAPI(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = patch.object(database, "DB_PATH", Path(self.temp.name)/"test.db")
        self.database.start()
        self.addCleanup(self.database.stop)
        self.email = patch("backend.app.routers.authentication.send_link")
        self.deliver = self.email.start()
        self.addCleanup(self.email.stop)
        self.client = TestClient(app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def register(self, address, verify=True):
        client = TestClient(app)
        email = f"{address}@example.org"
        credentials = {"email":email,"password":PASSWORD}
        self.assertEqual(client.post("/api/auth/register",json=credentials).status_code,202)
        token = self.deliver.call_args.args[2]
        self.assertEqual(client.post("/api/auth/login",json=credentials).status_code,200)
        if verify:
            self.assertEqual(client.post("/api/auth/verify",json={"token":token}).status_code,200)
        return client,client.get("/api/auth/me").json()["id"],token

    def onboard(self, client, name, track="backend", roles=None, size=2):
        role = client.put("/api/users/me/onboarding/roles",json={"roles":roles or ["developer","student"]})
        self.assertEqual(role.status_code,200,role.text)
        self.assertEqual(client.get("/api/auth/me").json()["onboarding_step"],2)
        self.assertEqual(client.get("/api/users/me").json()["roles"],roles or ["developer","student"])
        sections = {
            "personal":{"name":name,"headline":"Collaborator","timezone":"Asia/Kolkata","experience_years":1,"languages":["English"]},
            "skills":{"skills":[{"name":"Python" if track=="backend" else "React","track":track,"proficiency":"practising","priority":"primary"}],
                      "interests":["Accessibility"],"domains":["Education"]},
            "collaboration":{"hours":8,"team_size":size,"communication":"balanced","commitment":"flexible",
                             "experience_level":"some_projects","goal":"build","working_hours":"09:00-14:30"},
        }
        for step, payload in sections.items():
            if step == "collaboration":
                self.assertEqual(client.post("/api/users/me/onboarding/integration/skip").status_code,200)
            response = client.put("/api/users/me/onboarding/"+step,json=payload)
            self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(client.post("/api/users/me/onboarding/career/skip").status_code,200)
        self.assertTrue(client.post("/api/users/me/onboarding/complete").json()["onboarded"])

    def test_role_workspaces_require_independent_approval(self):
        builder, _, _ = self.register("role-builder")
        recruiter, recruiter_id, _ = self.register("role-recruiter")
        organiser, organiser_id, _ = self.register("role-organiser")
        reviewer, reviewer_id, _ = self.register("role-reviewer")
        with database.db_session() as conn:
            conn.execute("UPDATE accounts SET reviewer=1 WHERE user_id=?", (reviewer_id,))
        affiliation = {"organisation": "Example Association", "name": "Test representative", "designation": "Lead",
                       "official_email": "contact@example.org", "website": "https://example.org", "evidence": "Public directory listing"}
        request = {**affiliation, "description": "An organisation running workshops"}
        challenge = {"title": "Build a test project", "domain": "Education", "problem_statement": "Prototype a learning tool.",
                     "source": "organisation"}
        self.assertEqual(builder.get("/api/recruitment/discover").status_code, 403)
        self.assertEqual(builder.post("/api/hackathons", json=challenge).status_code, 403)
        self.assertEqual(organiser.post("/api/workspaces/organiser/application", json=request).status_code, 202)
        self.assertEqual(recruiter.post("/api/workspaces/recruiter/application", json={**affiliation, "affiliation": "Employee"}).status_code, 202)
        self.assertTrue(organiser.get("/api/auth/me").json()["onboarded"])
        self.assertFalse(organiser.get("/api/auth/me").json()["builder_ready"])
        self.assertEqual(organiser.put("/api/workspaces/active", json={"workspace": "organiser"}).status_code, 403)
        self.assertEqual(organiser.post("/api/hackathons", json=challenge).status_code, 403)
        self.assertEqual(organiser.get("/api/workspaces/organiser/verification").status_code, 403)
        self.assertEqual(reviewer.get("/api/workspaces/organiser/verification").json()[0]["user_id"], organiser_id)
        decision = {"decision": "approved", "notes": "Affiliation confirmed in a test fixture."}
        self.assertEqual(reviewer.post(f"/api/workspaces/organiser/verification/{organiser_id}", json=decision).status_code, 200)
        self.assertEqual(reviewer.post(f"/api/recruitment/verification/{recruiter_id}", json={"decision": "approved"}).status_code, 200)
        self.assertEqual(recruiter.get("/api/auth/me").json()["available_workspaces"], ["recruiter"])
        self.assertEqual(recruiter.get("/api/recruitment/discover").status_code, 200)
        self.assertEqual(recruiter.post("/api/hackathons", json=challenge).status_code, 403)
        self.assertEqual(organiser.get("/api/recruitment/discover").status_code, 403)
        self.assertEqual(organiser.post("/api/hackathons", json=challenge).status_code, 201)
        self.assertEqual(organiser.get("/api/workspaces/organiser/overview").json()["events"][0]["title"], challenge["title"])
        self.assertEqual(organiser.post("/api/workspaces/organiser/application", json={**request, "organisation": "Other organisation"}).status_code, 409)
        self.onboard(organiser, "Test builder")
        self.assertEqual(organiser.put("/api/workspaces/active", json={"workspace": "builder"}).status_code, 200)
        self.assertEqual(organiser.get("/api/auth/me").json()["available_workspaces"], ["builder", "organiser"])

    def test_reviewed_external_challenge_lifecycle(self):
        builder, _, _ = self.register("challenge-builder")
        reviewer, reviewer_id, _ = self.register("challenge-reviewer")
        with database.db_session() as conn:
            conn.execute("UPDATE accounts SET reviewer=1 WHERE user_id=?", (reviewer_id,))
        link = "https://www.spaceappschallenge.org/2025/challenges/a-world-away-hunting-for-exoplanets-with-ai"
        listing = {"title": "A World Away: Hunting for Exoplanets with AI", "source_platform": "NASA Space Apps Challenge",
                   "organiser": "NASA", "official_url": link + "/", "domain": "Space technology", "archived": True}
        submission = builder.post("/api/challenges/submissions", json=listing)
        self.assertEqual(submission.status_code, 202, submission.text)
        self.assertEqual(builder.get("/api/challenges").json(), [])
        self.assertEqual(self.client.get("/api/public/challenges?archived=true").json(), [])
        self.assertEqual(builder.get("/api/challenges/submissions/review").status_code, 403)
        self.assertEqual(builder.post("/api/challenges/submissions", json={**listing, "official_url": link + "?utm_source=test"}).status_code, 409)
        self.assertEqual(reviewer.get("/api/challenges/submissions/review").json()[0]["listing"]["organiser"], "NASA")
        approval = reviewer.post(f"/api/challenges/submissions/{submission.json()['id']}/review",
                                 json={"decision": "approved", "notes": "Checked the official challenge archive."})
        self.assertEqual(approval.status_code, 200, approval.text)
        item = builder.get("/api/challenges?status=archived&source=NASA").json()[0]
        self.assertEqual(item["official_url"], link)
        self.assertEqual(item["source_platform"], "NASA Space Apps Challenge")
        self.assertEqual(item["organiser"], "NASA")
        self.assertIsNone(item["registration_url"])
        self.assertIsNone(item["format"])
        self.assertTrue(item["last_verified_at"])
        self.assertEqual(builder.get("/api/challenges?status=active").json(), [])
        self.assertEqual(self.client.get("/api/public/challenges").json(), [])
        public = self.client.get("/api/public/challenges?archived=true&q=NASA").json()[0]
        self.assertEqual(public["official_url"], link)
        self.assertNotIn("saved", public)
        self.assertNotIn("reasons", public)
        self.assertNotIn("user_id", public)
        self.assertEqual(self.client.put(f"/api/challenges/{item['id']}/saved").status_code, 401)
        saved = f"/api/challenges/{item['id']}/saved"
        self.assertTrue(builder.put(saved).json()["saved"])
        self.assertTrue(builder.get("/api/challenges?saved=true").json()[0]["saved"])
        self.assertEqual(reviewer.get("/api/challenges?saved=true").json(), [])
        self.assertFalse(builder.delete(saved).json()["saved"])
        self.assertEqual(builder.get("/api/challenges?saved=true").json(), [])

    def test_challenge_matching_selects_complementary_opted_in_members(self):
        builder, _, _ = self.register("match-anchor")
        peer, _, _ = self.register("match-similar")
        frontend, _, _ = self.register("match-complement")
        self.onboard(builder, "Backend anchor")
        self.onboard(peer, "Backend peer")
        self.onboard(frontend, "Frontend peer", track="frontend")
        created = builder.post("/api/hackathons", json={"title":"Education challenge", "domain":"Education", "source":"community",
            "problem_statement":"Publish an accessible learning tool.", "required_tracks":["backend","frontend"], "desired_skills":["Python","React"]})
        challenge_id = created.json()["id"]
        interest = f"/api/matching/challenges/{challenge_id}/interest"
        search = f"/api/matching/search?challenge_id={challenge_id}"
        self.assertEqual(builder.put(interest, json={"team_size":2}).status_code, 200)
        self.assertEqual(frontend.post("/api/matching/pool").status_code, 200)
        self.assertEqual(builder.post(search).json()["state"], "waiting")
        for person in (peer,frontend):
            self.assertTrue(person.put(interest, json={"team_size":2}).json()["interested"])
        result = builder.post(search)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["state"], "proposed")
        proposal = builder.get("/api/matching").json()["proposals"][0]
        self.assertEqual(proposal["challenge_title"], "Education challenge")
        self.assertEqual({member["name"] for member in proposal["members"]}, {"Backend anchor", "Frontend peer"})
        decision = f"/api/matching/proposals/{proposal['id']}/decision"
        self.assertEqual(peer.post(decision, json={"decision":"accepted"}).status_code, 404)
        self.assertEqual(builder.get("/api/teams").json(), [])
        team = frontend.post(decision, json={"decision":"accepted"}).json()["team_id"]
        self.assertEqual(builder.get("/api/teams").json()[0]["hackathon_id"], challenge_id)
        self.assertEqual(peer.get(f"/api/challenges?team_id={team}").status_code, 404)
        recommendations = frontend.get(f"/api/challenges?team_id={team}&recommended=true").json()
        self.assertEqual(recommendations[0]["id"], challenge_id)
        self.assertIn("Matches your interest in Education", recommendations[0]["reasons"])

    def test_organiser_event_and_partnership_workflows(self):
        organiser, organiser_id, _ = self.register("event-owner")
        reviewer, reviewer_id, _ = self.register("event-reviewer")
        builder, _, _ = self.register("event-builder")
        teammate, _, _ = self.register("event-teammate")
        self.onboard(builder, "Event builder")
        self.onboard(teammate, "Event teammate", track="frontend")
        with database.db_session() as conn:
            conn.execute("UPDATE accounts SET reviewer=1 WHERE user_id=?", (reviewer_id,))
        affiliation = {"organisation":"Example Organisation", "name":"Event lead", "designation":"Programme lead",
                       "official_email":"contact@example.org", "website":"https://example.org", "evidence":"Directory listing",
                       "description":"An event affiliation fixture"}
        self.assertEqual(organiser.post("/api/workspaces/organiser/application", json=affiliation).status_code, 202)
        data = {"title":"Example event", "domain":"Education", "summary":"Build accessible educational resources.",
                "eligibility":"Open to test participants", "format":"online", "team_min":1, "team_max":4,
                "registration_deadline":(datetime.now(UTC)+timedelta(days=1)).isoformat(),
                "submission_deadline":(datetime.now(UTC)+timedelta(days=2)).isoformat()}
        self.assertEqual(organiser.post("/api/events", json=data).status_code, 403)
        approval = {"decision":"approved", "notes":"Confirmed the fixture affiliation."}
        self.assertEqual(reviewer.post(f"/api/workspaces/organiser/verification/{organiser_id}", json=approval).status_code, 200)
        result = organiser.post("/api/events", json=data)
        self.assertEqual(result.status_code, 201, result.text)
        event = '/api/events/' + result.json()['id']
        self.assertEqual(builder.get(event+'/manage').status_code, 403)
        statement = organiser.post(event+'/statements', json={"title":"Improve accessibility", "summary":"Make a keyboard-accessible demo."})
        self.assertEqual(statement.status_code, 201, statement.text)
        self.assertEqual(builder.post(event+'/registrations', json={"statement_id":statement.json()['id']}).status_code, 201)
        self.assertEqual(builder.post(event+'/registrations', json={"statement_id":statement.json()['id']}).status_code, 201)
        registrations = organiser.get(event+'/manage').json()['registrations']
        self.assertEqual(len(registrations), 1)
        self.assertEqual(organiser.put(event+f"/registrations/{registrations[0]['id']}/completion", json={"achievement":"Participant"}).status_code, 200)
        self.assertEqual(builder.get(event).json()['achievements'], ['Participant'])
        self.assertEqual(reviewer.get(event+'/judging').status_code, 404)
        self.assertEqual(organiser.post(event+'/judges', json={"email":"event-reviewer@example.org"}).status_code, 201)
        self.assertEqual(reviewer.get(event+'/judging').status_code, 200)
        self.assertEqual(builder.get(event+'/judging').status_code, 404)
        for participant in (builder,teammate):
            self.assertEqual(participant.post("/api/matching/pool").status_code, 200)
        proposal = builder.post("/api/matching/search").json()["id"]
        team_id = teammate.post(f"/api/matching/proposals/{proposal}/decision",json={"decision":"accepted"}).json()["team_id"]
        team = f"/api/teams/{team_id}"
        linked = builder.put(team+"/project",json={"name":"Test team","title":"Learning tool","objectives":"Produce an accessible demo.",
                                                  "hackathon_id":result.json()["id"]})
        self.assertEqual(linked.status_code, 200, linked.text)
        self.assertEqual(builder.post(event+"/registrations",json={"team_id":team_id,"statement_id":statement.json()["id"]}).status_code, 201)
        submission = teammate.post(team+"/submissions",json={"title":"Learning tool","summary":"An accessible test project.",
                                                              "repo_url":"https://example.org/project"})
        self.assertEqual(submission.status_code, 201, submission.text)
        submission_id = submission.json()["id"]
        self.assertEqual(reviewer.get(event+"/judging").json()["submissions"][0]["id"],submission_id)
        score = {"innovation_score":7,"execution_score":8,"impact_score":7,"comments":"A useful mock evaluation for the isolated event test."}
        self.assertEqual(builder.put(event+f"/judging/{submission_id}",json=score).status_code,404)
        self.assertEqual(reviewer.put(event+f"/judging/{submission_id}",json=score).status_code,200)
        self.assertEqual(organiser.get(event+'/manage').json()['evaluations'][0]['execution_score'],8)
        self.assertEqual(organiser.post(event+'/announcements', json={"title":"Event update","body":"The fixture event is now open."}).status_code, 201)
        self.assertEqual(builder.get(event).json()['announcements'][0]['title'], 'Event update')
        partnership = self.client.post('/api/events/partnerships', json={"organisation_name":"Example Organisation", "website":"https://example.org",
            "contact_name":"Test contact", "contact_email":"contact@example.org", "goals":"Coordinate an education event."})
        self.assertEqual(partnership.status_code, 202, partnership.text)
        self.assertEqual(builder.get('/api/events/partnerships/review').status_code, 403)
        self.assertEqual(reviewer.get('/api/events/partnerships/review').json()[0]['id'], partnership.json()['id'])
        review_url = f"/api/events/partnerships/{partnership.json()['id']}/review"
        self.assertEqual(reviewer.post(review_url, json=approval).json()['status'], 'approved')
        self.assertEqual(reviewer.post(review_url, json=approval).status_code, 404)

    def test_registration_tokens_and_sessions(self):
        self.assertEqual(self.client.get("/api/health").status_code,200)
        self.assertEqual(self.client.get("/api/teams").status_code,401)
        self.assertEqual(self.client.post("/api/auth/register",json={"email":"bad","password":"password"}).status_code,422)
        a,uid,token = self.register("new",False)
        self.assertFalse(a.get("/api/auth/me").json()["verified"])
        self.assertEqual(a.get("/api/users/me").status_code,403)
        self.assertEqual(a.post("/api/auth/verify",json={"token":"invalid-token-example-00000"}).status_code,400)
        b,_,_ = self.register("second",False)
        self.assertEqual(b.post("/api/auth/verify",json={"token":token}).status_code,403)
        self.assertEqual(a.post("/api/auth/verify",json={"token":token}).status_code,200)
        self.assertEqual(a.post("/api/auth/verify",json={"token":token}).status_code,400)
        cookie = a.cookies.get("cohertia_session")
        with database.db_session() as conn:
            row = conn.execute("SELECT token_hash FROM auth_sessions WHERE user_id=?", (uid,)).fetchone()
            self.assertNotEqual(row["token_hash"],cookie)
            conn.execute("UPDATE auth_sessions SET expires_at=? WHERE user_id=?", (timestamp()+90,uid))
        self.assertEqual(a.post("/api/auth/renew").status_code,200)
        self.assertNotEqual(a.cookies.get("cohertia_session"),cookie)
        self.assertEqual(a.post("/api/auth/logout",headers={"Origin":"https://foreign.example"}).status_code,403)
        self.assertEqual(a.post("/api/auth/logout").status_code,200)
        self.assertEqual(a.get("/api/auth/me").status_code,401)
        self.assertEqual(a.post("/api/auth/login",json={"email":"new@example.org","password":"bad"}).status_code,401)

    def test_password_reset_revokes_sessions_and_account_deletion(self):
        a,uid,_ = self.register("reset")
        self.assertEqual(a.post("/api/auth/forgot",json={"email":"reset@example.org"}).status_code,202)
        token = self.deliver.call_args.args[2]
        credentials = {"email":"reset@example.org","password":"updated test password"}
        self.assertEqual(a.post("/api/auth/reset",json={"token":token,"password":credentials["password"]}).status_code,200)
        self.assertEqual(a.get("/api/auth/me").status_code,401)
        self.assertEqual(a.post("/api/auth/reset",json={"token":token,"password":credentials["password"]}).status_code,400)
        self.assertEqual(a.post("/api/auth/login",json=credentials).status_code,200)
        self.assertEqual(a.request("DELETE","/api/auth/account",json={"confirmation":"DELETE","password":"incorrect"}).status_code,403)
        self.assertEqual(a.request("DELETE","/api/auth/account",json={"confirmation":"DELETE","password":credentials["password"]}).status_code,200)
        with database.db_session() as conn:
            self.assertIsNone(conn.execute("SELECT 1 FROM users WHERE id=?", (uid,)).fetchone())
        self.assertEqual(a.get("/api/auth/me").status_code,401)

    def test_expired_verification_rate_limits_and_unavailable_providers(self):
        a,uid,token = self.register("expired",False)
        with database.db_session() as conn:
            conn.execute("UPDATE auth_tokens SET expires_at=? WHERE user_id=?", (timestamp()-1,uid))
        self.assertEqual(a.post("/api/auth/verify",json={"token":token}).status_code,400)
        with patch.dict(os.environ, {"COHERTIA_GOOGLE_CLIENT_ID":"","COHERTIA_GOOGLE_CLIENT_SECRET":""}):
            self.assertEqual(a.get("/api/auth/oauth/google/start").status_code,503)
        self.deliver.side_effect = HTTPException(503,"Email unavailable")
        self.assertEqual(a.post("/api/auth/resend",json={"email":"expired@example.org"}).status_code,503)
        self.assertFalse(a.get("/api/auth/me").json()["verified"])
        for _ in range(4):
            a.post("/api/auth/resend",json={"email":"expired@example.org"})
        self.assertEqual(a.post("/api/auth/resend",json={"email":"expired@example.org"}).status_code,429)

    def test_oauth_callback_state_browser_binding_and_no_email_linking(self):
        a,uid,_ = self.register("existing")
        other = TestClient(app)
        env = {"COHERTIA_GITHUB_CLIENT_ID":"client","COHERTIA_GITHUB_CLIENT_SECRET":"test-secret"}
        with patch.dict(os.environ,env), patch("backend.app.routers.oauth.oauth_identity",return_value=("subject","existing@example.org",{"username":"authenticated"})) as identity:
            start = other.get("/api/auth/oauth/github/start",follow_redirects=False)
            state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
            callback = "/api/auth/oauth/github/callback?code=example&state="+state
            self.assertTrue(a.get(callback,follow_redirects=False).headers["location"].endswith("#oauth-error"))
            identity.assert_not_called()
            self.assertTrue(other.get(callback,follow_redirects=False).headers["location"].endswith("#oauth-existing"))
            start = a.get("/api/auth/oauth/github/start?connect=true",follow_redirects=False)
            state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
            callback = "/api/auth/oauth/github/callback?code=example&state="+state
            self.assertTrue(a.get(callback,follow_redirects=False).headers["location"].endswith("#integration"))
            self.assertTrue(a.get(callback,follow_redirects=False).headers["location"].endswith("#oauth-error"))
            self.assertIn("github",a.get("/api/users/me").json()["integrations"])
            start = other.get("/api/auth/oauth/github/start",follow_redirects=False)
            state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
            self.assertTrue(other.get("/api/auth/oauth/github/callback?code=example&state="+state,follow_redirects=False).headers["location"].endswith("#home"))
            self.assertEqual(other.get("/api/auth/me").json()["id"],uid)

    def test_oauth_new_account_and_github_failure(self):
        with patch.dict(os.environ,{"COHERTIA_GOOGLE_CLIENT_ID":"client","COHERTIA_GOOGLE_CLIENT_SECRET":"test"}),              patch("backend.app.routers.oauth.oauth_identity",return_value=("google-1","oauth@example.org",{})):
            start = self.client.get("/api/auth/oauth/google/start",follow_redirects=False)
            state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
            self.client.get("/api/auth/oauth/google/callback",params={"state":state,"code":"sample"},follow_redirects=False)
            self.assertTrue(self.client.get("/api/auth/me").json()["verified"])
        def fail(request):
            return httpx.Response(503,request=request)
        with httpx.Client(transport=httpx.MockTransport(fail)) as github:
            with self.assertRaises(httpx.HTTPStatusError):
                fetch_github_profile_summary(github,{"login":"real-profile"})

    def test_legacy_fixture_data_is_excluded_from_live_routes(self):
        seed_database_if_empty(database.DB_PATH)
        person,_,_ = self.register("authentic")
        self.onboard(person,"Authentic")
        person.post("/api/matching/pool").raise_for_status()
        self.assertEqual(person.post("/api/matching/search").json()["state"],"waiting")
        self.assertEqual(person.get("/api/hackathons").json(),[])
        self.assertEqual(person.get("/api/teams").json(),[])
        self.assertEqual(person.get("/api/recruitment/opportunities").json(),[])
        self.assertEqual(person.get("/api/verification/evidence").json()["items"],[])

    def test_verified_journey_matching_privacy_and_project(self):
        a,aid,_ = self.register("alice")
        b,bid,_ = self.register("beth")
        outsider,_,_ = self.register("outsider")
        self.assertEqual(a.get("/api/teams").json(),[])
        self.assertEqual(a.get("/api/hackathons").json(),[])
        self.assertEqual(a.get("/api/recruitment/opportunities").json(),[])
        self.assertEqual(a.post("/api/matching/pool").status_code,409)
        self.assertEqual(a.put("/api/users/me/onboarding/skills",json={"skills":[]}).status_code,409)
        self.onboard(a,"Alice")
        self.onboard(b,"Beth","frontend")
        self.assertEqual(a.post("/api/matching/pool").status_code,200)
        self.assertEqual(a.post("/api/matching/search").json()["state"],"waiting")
        self.assertEqual(b.post("/api/matching/pool").status_code,200)
        first = a.post("/api/matching/search")
        self.assertEqual(first.status_code,200,first.text)
        proposal = first.json()["id"]
        self.assertEqual(a.get("/api/teams").json(),[])
        self.assertFalse(outsider.get("/api/matching").json()["proposals"])
        self.assertEqual(outsider.post(f"/api/matching/proposals/{proposal}/decision",json={"decision":"accepted"}).status_code,404)
        bview = b.get("/api/matching").json()["proposals"][0]
        self.assertEqual({item["name"] for item in bview["members"]},{"Alice","Beth"})
        self.assertTrue(any("accessibility" in line for line in bview["rationale"]))
        self.assertEqual(b.post(f"/api/matching/proposals/{proposal}/decision",json={"decision":"declined"}).json()["status"],"declined")
        self.assertEqual(a.get("/api/teams").json(),[])
        self.assertEqual(a.post("/api/matching/search").json()["state"],"waiting")
        proposal = b.post("/api/matching/search").json()["id"]
        result = a.post(f"/api/matching/proposals/{proposal}/decision",json={"decision":"accepted"})
        self.assertEqual(result.status_code,200,result.text)
        team_id = result.json()["team_id"]
        self.assertEqual(b.post(f"/api/matching/proposals/{proposal}/decision",json={"decision":"accepted"}).json()["team_id"],team_id)
        endpoint = f"/api/teams/{team_id}"
        self.assertEqual(outsider.get(endpoint+"/workspace").status_code,404)
        self.assertEqual(outsider.post(endpoint+"/messages",json={"content":"Not authorised"}).status_code,404)
        self.assertEqual(a.post(endpoint+"/messages",json={"content":"Hello team","sender_id":bid}).status_code,422)
        self.assertEqual(a.post(endpoint+"/messages",json={"content":"Hello team"}).status_code,201)
        challenge = a.post("/api/hackathons",json={"title":"Open knowledge gaps","domain":"Education","source":"community","problem_statement":"Explore gaps in public teaching material."})
        self.assertEqual(challenge.status_code,201,challenge.text)
        project = a.put(endpoint+"/project",json={"name":"Field Notes","title":"Lesson Index","objectives":"Index accessible resources.","hackathon_id":challenge.json()["id"]})
        self.assertEqual(project.status_code,200,project.text)
        task = b.post(endpoint+"/tasks",json={"title":"Build the search form","assignee_id":bid})
        self.assertEqual(task.status_code,201,task.text)
        self.assertEqual(b.patch(endpoint+"/tasks/"+task.json()["id"],json={"status":"done"}).status_code,200)
        milestone = a.post(endpoint+"/milestones",json={"title":"First prototype","target_date":"2027-01-15"})
        self.assertEqual(milestone.status_code,201,milestone.text)
        self.assertEqual(a.patch(endpoint+"/milestones/"+milestone.json()["id"],json={"status":"completed"}).status_code,200)
        file = a.post(endpoint+"/uploads",params={"filename":"notes.txt"},content=b"Project evidence")
        self.assertEqual(file.status_code,201,file.text)
        self.assertEqual(b.get(endpoint+"/uploads/"+file.json()["id"]).content,b"Project evidence")
        self.assertEqual(outsider.get(endpoint+"/uploads/"+file.json()["id"]).status_code,404)
        sub = a.post(endpoint+"/submissions",json={"title":"Lesson Index","summary":"Searchable teaching material","repo_url":"https://example.org/repository"})
        self.assertEqual(sub.status_code,201,sub.text)
        review = a.post(endpoint+"/peer-evaluations",json={"evaluatee_id":bid,"technical_rating":4,"collaboration_rating":4,"non_coding_rating":4,"communication_rating":4,"feedback":"Beth implemented the search form."})
        self.assertEqual(review.status_code,201,review.text)
        ws = b.get(endpoint+"/workspace").json()
        self.assertEqual(ws["messages"][0]["sender_id"],aid)
        self.assertEqual(ws["peer_reviews"][0]["technical_rating"],4)
        self.assertEqual(ws["tasks"][0]["status"],"done")
        sources = b.get("/api/verification/sources").json()
        self.assertEqual(sources["project"][0]["id"],sub.json()["id"])
        self.assertEqual(sources["peer_review"][0]["id"],review.json()["id"])
        record = {"title":"Search form","skill_name":"React","source":"peer_review","record_id":review.json()["id"],
                  "limitations":"The teammate reviewed my work on one feature."}
        self.assertEqual(outsider.post("/api/verification/evidence",json=record).status_code,404)
        self.assertEqual(b.post("/api/verification/evidence",json=record).status_code,201)
        self.assertIn("Beth implemented",b.get("/api/verification/evidence").json()["items"][0]["record_summary"])
        self.assertIn("team_submission",{value["kind"] for value in b.get("/api/users/me").json()["activity"]})
        self.assertEqual(b.post(endpoint+"/leave").status_code,200)
        self.assertEqual(b.get(endpoint+"/workspace").status_code,404)
        self.assertTrue(a.get(endpoint+"/workspace").json()["team"]["members"])

    def test_team_recruitment_and_replacement_require_consent(self):
        a,aid,_ = self.register("member-a")
        b,bid,_ = self.register("member-b")
        c,cid,_ = self.register("replacement")
        employer,eid,_ = self.register("employer")
        self.onboard(a,"Member A")
        self.onboard(b,"Member B")
        self.onboard(c,"Replacement")
        self.onboard(employer,"Employer",roles=["recruiter"])
        a.post("/api/matching/pool").raise_for_status()
        b.post("/api/matching/pool").raise_for_status()
        proposal = a.post("/api/matching/search").json()["id"]
        team = b.post(f"/api/matching/proposals/{proposal}/decision",json={"decision":"accepted"}).json()["team_id"]
        a.post(f"/api/teams/{team}/submissions",json={
            "title":"Real project","summary":"Work by both consenting members","repo_url":"https://example.org/repository",
        }).raise_for_status()
        employer.post("/api/recruitment/verification",json={
            "organisation":"Sample employer","website":"https://example.org","justification":"I manage the engineering team.",
        }).raise_for_status()
        with database.db_session() as conn:
            conn.execute("UPDATE accounts SET reviewer=1 WHERE user_id=?", (aid,))
        a.post(f"/api/recruitment/verification/{eid}",json={"decision":"approved"}).raise_for_status()
        share = {"share_candidate":False,"share_evidence":False,"share_team":True}
        a.put("/api/users/me/privacy",json=share).raise_for_status()
        self.assertEqual(employer.get("/api/recruitment/discover").json()["teams"],[])
        b.put("/api/users/me/privacy",json=share).raise_for_status()
        self.assertEqual(employer.get("/api/recruitment/discover").json()["teams"][0]["id"],team)
        self.assertEqual(employer.put(f"/api/recruitment/pipeline/shortlist/team/{team}",json={}).status_code,200)
        self.assertEqual(employer.get("/api/recruitment/pipeline/shortlist").json()[0]["target_id"],team)
        offer = employer.post("/api/recruitment/offers",json={
            "team_id":team,"title":"Project collaboration","message":"Would the team like to discuss a paid collaboration?",
            "engagement_type":"group_internship",
        })
        self.assertEqual(offer.status_code,201,offer.text)
        offer_id = offer.json()["id"]
        route = f"/api/recruitment/offers/{offer_id}/decision"
        self.assertEqual(c.post(route,json={"decision":"accepted"}).status_code,404)
        self.assertEqual(a.post(route,json={"decision":"accepted"}).json()["status"],"awaiting_member_consent")
        self.assertEqual(b.post(route,json={"decision":"accepted"}).json()["status"],"accepted")
        b.post(f"/api/teams/{team}/leave").raise_for_status()
        c.post("/api/matching/pool").raise_for_status()
        proposal = a.post("/api/matching/search",params={"replacement_team_id":team}).json()["id"]
        self.assertEqual(c.get(f"/api/teams/{team}/workspace").status_code,404)
        formed = c.post(f"/api/matching/proposals/{proposal}/decision",json={"decision":"accepted"}).json()
        self.assertEqual(formed["team_id"],team)
        self.assertEqual({item["user_id"] for item in a.get("/api/teams").json()[0]["members"]},{aid,cid})
        self.assertEqual(employer.get("/api/recruitment/discover").json()["teams"],[])
        self.assertEqual(employer.get("/api/recruitment/pipeline/shortlist").json(),[])

    def test_recruiter_approval_listing_and_evidence_consent(self):
        a,aid,_ = self.register("candidate")
        r,rid,_ = self.register("recruiter")
        reviewer,admin,_ = self.register("reviewer")
        second,second_id,_ = self.register("second-reviewer")
        self.onboard(a,"Candidate")
        self.onboard(r,"Recruiter",roles=["recruiter"])
        with database.db_session() as conn:
            conn.execute("UPDATE accounts SET reviewer=1 WHERE user_id IN (?,?)", (admin,second_id))
        opportunity = {"title":"Python engineer","type":"full_time","location":"Remote","remote_policy":"remote","domain":"Education",
                       "description":"Build open educational tools","eligibility":"Experience with Python","application_url":"https://example.org/apply","skills":["Python"]}
        self.assertEqual(r.post("/api/recruitment/opportunities",json=opportunity).status_code,403)
        self.assertEqual(r.post("/api/recruitment/verification",json={"organisation":"Example Institute","website":"https://example.org",
                         "justification":"I manage engineering at the institute."}).status_code,202)
        self.assertEqual(r.post(f"/api/recruitment/verification/{rid}",json={"decision":"approved"}).status_code,403)
        self.assertEqual(reviewer.post(f"/api/recruitment/verification/{rid}",json={"decision":"approved"}).status_code,200)
        published = r.post("/api/recruitment/opportunities",json=opportunity)
        self.assertEqual(published.status_code,201,published.text)
        listing = a.get("/api/recruitment/opportunities").json()[0]
        self.assertIsNone(listing["salary_min"])
        self.assertEqual(listing["application_url"],"https://example.org/apply")
        self.assertTrue(listing["reasons"])
        evidence = a.post("/api/verification/evidence",json={"title":"Repository contribution","skill_name":"Python","source":"project",
                          "reference":"https://example.org/project","limitations":"Shows the module I developed."})
        self.assertEqual(evidence.status_code,201,evidence.text)
        eid = evidence.json()["id"]
        self.assertEqual(a.post(f"/api/verification/evidence/{eid}/review",json={"outcome":"project_demonstrated","notes":"Confirmed contributor."}).status_code,403)
        self.assertEqual(reviewer.post(f"/api/verification/evidence/{eid}/review",json={"outcome":"assessment_verified","notes":"Confirmed contributor."}).status_code,422)
        self.assertEqual(reviewer.post(f"/api/verification/evidence/{eid}/review",json={"outcome":"project_demonstrated","notes":"Confirmed contributor."}).status_code,200)
        self.assertEqual(r.get("/api/recruitment/discover").json()["candidates"],[])
        self.assertEqual(a.put("/api/users/me/privacy",json={"share_candidate":True,"share_evidence":True,"share_team":False}).status_code,200)
        self.assertEqual(r.get("/api/recruitment/discover").json()["candidates"][0]["id"],aid)
        self.assertIsNone(r.get("/api/recruitment/discover",params={"blind":True}).json()["candidates"][0]["name"])
        correction = a.post(f"/api/verification/evidence/{eid}/disputes",json={"reason":"The ownership note needs additional context."})
        self.assertEqual(correction.status_code,201,correction.text)
        self.assertEqual(r.get("/api/recruitment/discover").json()["candidates"],[])
        dispute_id = correction.json()["id"]
        resolution = {"resolution":"The supporting evidence confirms authorship.","withdraw":False}
        self.assertEqual(reviewer.post(f"/api/verification/disputes/{dispute_id}/resolve",json=resolution).status_code,403)
        self.assertEqual(second.post(f"/api/verification/disputes/{dispute_id}/resolve",json=resolution).status_code,200)
        self.assertEqual(len(r.get("/api/recruitment/discover").json()["candidates"]),1)
        listing_id = published.json()["id"]
        pipeline = "/api/recruitment/pipeline"
        requirements = r.get(f"{pipeline}/recommendations?opportunity_id={listing_id}").json()
        self.assertEqual(requirements['candidates'][0]['covered_skills'], ['Python'])
        self.assertEqual(requirements['teams'], [])
        self.assertEqual(a.get(f"{pipeline}/shortlist").status_code, 403)
        shortlist = f"{pipeline}/shortlist/candidate/{aid}"
        self.assertEqual(r.put(shortlist,json={"stage":"interviewing","notes":"Discuss contributing to the project."}).status_code,200)
        self.assertEqual(r.put(shortlist,json={}).status_code,200)
        self.assertEqual(r.get(f"{pipeline}/shortlist").json()[0]['stage'], 'interviewing')
        proposal = {"candidate_id":aid,"opportunity_id":listing_id,"title":"Python position","message":"We would like to discuss the published role."}
        offered = r.post(f"{pipeline}/individual-offers",json=proposal)
        self.assertEqual(offered.status_code,201,offered.text)
        self.assertEqual(r.post(f"{pipeline}/individual-offers",json=proposal).status_code,409)
        decision = f"{pipeline}/individual-offers/{offered.json()['id']}/decision"
        self.assertEqual(reviewer.post(decision,json={"decision":"accepted"}).status_code,404)
        self.assertEqual(a.get(f"{pipeline}/individual-offers").json()[0]['direction'], 'received')
        self.assertEqual(a.post(decision,json={"decision":"accepted"}).json()['status'], 'accepted')
        another = r.post(f"{pipeline}/individual-offers",json={**proposal,"title":"Follow-up position"})
        self.assertEqual(another.status_code,201,another.text)
        self.assertEqual(a.put("/api/users/me/privacy",json={"share_candidate":False,"share_evidence":True,"share_team":False}).status_code,200)
        self.assertEqual(r.get(f"{pipeline}/shortlist").json(),[])
        sent = r.get(f"{pipeline}/individual-offers").json()
        self.assertIsNone(sent[0]['candidate_name'])
        self.assertEqual(next(offer for offer in sent if offer['id']==another.json()['id'])['status'],'withdrawn')
        self.assertEqual(r.post(f"{pipeline}/individual-offers",json=proposal).status_code,404)
        self.assertEqual(a.post(f"/api/recruitment/opportunities/{listing_id}/close").status_code,403)
        self.assertEqual(r.get("/api/recruitment/my-opportunities").json()[0]["id"],listing_id)
        self.assertEqual(r.post(f"/api/recruitment/opportunities/{listing_id}/close").status_code,200)
        self.assertEqual(a.get("/api/recruitment/opportunities").json(),[])


if __name__ == "__main__":
    unittest.main()
