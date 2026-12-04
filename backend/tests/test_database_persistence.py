from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import database
from backend.app.auth import create_account, passwords
from backend.app.backup import snapshot
from backend.app.database import db_session, init_db, journal_mode
from backend.app.main import app


class DatabasePersistence(unittest.TestCase):
    def test_journal_mode_uses_wal_only_on_fixed_sqlite_versions(self):
        self.assertEqual(journal_mode((3, 40, 1)), "DELETE")
        self.assertEqual(journal_mode((3, 51, 2)), "DELETE")
        self.assertEqual(journal_mode((3, 51, 3)), "WAL")
        self.assertEqual(journal_mode((3, 44, 6)), "WAL")
        self.assertEqual(journal_mode((3, 50, 7)), "WAL")

    def test_saved_profile_across_server_lifespans_and_devices(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(database, "DB_PATH", folder / "profile.db"))
        self.enterContext(patch.dict(os.environ, {"COHERTIA_SMTP_HOST":"","COHERTIA_ORIGIN":"http://localhost"}))
        credentials = {"email":"profile@example.org","password":"synthetic profile password"}
        sections = (
            ("roles", {"roles":["student","working_professional"]}),
            ("personal", {"name":"Test Builder","headline":"Engineer","bio":"Test-only biography","country":"India",
                          "timezone":"Asia/Kolkata","education":"Test education","experience":"Test experience",
                          "experience_years":2.5,"languages":["English"],"portfolio":["https://example.org/work"],
                          "picture":"https://example.org/picture.png"}),
            ("skills", {"skills":[{"name":"Python","track":"backend","proficiency":"experienced","priority":"primary"}],
                        "interests":["Accessibility"],"domains":["Education"],"learning":["React"],"previous_experience":"Test project"}),
            ("integration", {"linkedin":"https://example.org/professional","portfolio":"https://example.org/work"}),
            ("collaboration", {"hours":9,"team_size":4,"communication":"balanced","commitment":"flexible",
                               "experience_level":"some_projects","goal":"build","working_hours":"09:00-14:00",
                               "working_style":"deep_focus","leadership":"co_lead","collaboration":"pair_programming"}),
            ("career", {"looking_for":["remote","internship"],"preferred_roles":["Developer"],
                        "preferred_locations":["Remote"],"min_salary_usd":18000}),
        )
        with TestClient(app, base_url="http://localhost") as first:
            with db_session() as conn:
                create_account(conn, credentials["email"], passwords.hash(credentials["password"]), verified=True)
            first.post("/api/auth/login", json=credentials).raise_for_status()
            for name, details in sections:
                first.put(f"/api/users/me/onboarding/{name}",json=details).raise_for_status()
            first.post("/api/users/me/onboarding/complete").raise_for_status()
            first.put("/api/users/me/privacy",json={"share_candidate":True,"share_evidence":True,"share_team":False}).raise_for_status()
            first.post("/api/auth/logout").raise_for_status()
        with TestClient(app, base_url="http://localhost") as second:
            self.assertEqual(second.get("/api/users/me").status_code, 401)
            second.post("/api/auth/login", json=credentials).raise_for_status()
            saved = second.get("/api/users/me").json()
            self.assertTrue(saved["onboarded"])
            for name, details in sections:
                self.assertEqual(saved["details"][name], details)
            self.assertEqual(saved["privacy"], {"share_candidate":True,"share_evidence":True,"share_team":False})

    def test_concurrent_writes_restart_and_online_backup(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        database = folder / "live.db"
        copy = folder / "snapshot.db"
        init_db(database)
        with db_session(database) as conn:
            self.assertEqual(conn.execute("PRAGMA journal_mode").fetchone()[0], journal_mode().lower())

        def store(index):
            with db_session(database) as conn:
                user_id = create_account(conn, f"test-{index}@example.org", None, verified=True)
                conn.execute("UPDATE profile_details SET details_json=? WHERE user_id=?", ('{"saved":true}', user_id))
                return user_id

        with ThreadPoolExecutor(max_workers=4) as threads:
            users = set(threads.map(store, range(12)))
        with db_session(database) as live:
            self.assertEqual(live.execute("SELECT COUNT(*) FROM accounts").fetchone()[0], len(users))
            snapshot(database, copy)
        with self.assertRaises(FileExistsError):
            snapshot(database, copy)
        init_db(database)
        init_db(copy)
        for file in (database, copy):
            with db_session(file) as conn:
                rows = conn.execute("SELECT user_id,details_json FROM profile_details").fetchall()
                self.assertEqual({row["user_id"] for row in rows}, users)
                self.assertTrue(all(row["details_json"] == '{"saved":true}' for row in rows))
