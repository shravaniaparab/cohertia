import tempfile
import unittest
from http.cookies import SimpleCookie
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from fastapi import HTTPException, Request, Response

from backend.app import auth, database
from backend.app.routers import authentication, oauth, users


def request_with(**cookies):
    header = "; ".join(f"{name}={value}" for name, value in cookies.items()).encode()
    return Request({"type": "http", "headers": [(b"cookie", header)]})


def cookie_from(response, name):
    cookies = SimpleCookie()
    for header in response.headers.getlist("set-cookie"):
        cookies.load(header)
    return cookies[name].value


class DeletionReauthentication(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(database, "DB_PATH", Path(folder) / "test.db"))
        self.enterContext(patch.object(oauth, "credentials", return_value=("test", "test")))
        database.init_db()
        response = Response()
        with database.db_session() as conn:
            self.user = auth.create_account(conn, "builder@example.org", None, verified=True)
            conn.execute("INSERT INTO external_accounts VALUES (?,?,?,?,?)",
                         ("google", "linked", self.user, "{}", auth.timestamp()))
            auth.create_session(conn, response, self.user)
            conn.execute("UPDATE auth_sessions SET hard_expires_at=hard_expires_at-3600")
        self.session = cookie_from(response, auth.COOKIE)

    def callback(self, subject):
        cookies = {auth.COOKIE: self.session}
        start = oauth.start("google", request_with(**cookies), intent="delete")
        cookies[oauth.STATE_COOKIE] = cookie_from(start, oauth.STATE_COOKIE)
        state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
        with patch.object(oauth, "oauth_identity", return_value=(subject, None, {})):
            return oauth.callback("google", request_with(**cookies), state, "test-code")

    def test_mismatched_identity_cannot_refresh_session(self):
        result = self.callback("another-account")
        self.assertTrue(result.headers["location"].endswith("reauth=mismatch"))
        request = request_with(**{auth.COOKIE: self.session})
        with self.assertRaises(HTTPException) as error:
            authentication.delete_account(authentication.DeleteInput(confirmation="DELETE"),
                                          auth.session_account(request), request, Response())
        self.assertEqual(error.exception.status_code, 403)

    def test_verified_callback_requires_separate_delete_request(self):
        result = self.callback("linked")
        self.assertTrue(result.headers["location"].endswith("confirm_delete=1"))
        request = request_with(**{auth.COOKIE: cookie_from(result, auth.COOKIE)})
        account = auth.session_account(request)
        self.assertEqual(account["user_id"], self.user)
        self.assertTrue(auth.is_recent_auth(account))
        self.assertIsNone(auth.session_account(request_with(**{auth.COOKIE: self.session})))
        authentication.delete_account(authentication.DeleteInput(confirmation="DELETE"), account, request, Response())
        self.assertIsNone(auth.session_account(request))

    def test_timezone_catalog_and_idempotent_migrations(self):
        database.init_db()
        zones = {row["id"]: row["label"] for row in users.list_timezones()}
        self.assertIn("UTC+05:30", zones["Asia/Kolkata"])
        with database.db_session() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0], 1)

    def test_invalid_timezone_keeps_progress_and_optional_history_can_be_empty(self):
        account = {"user_id": self.user}
        users.save_roles(users.Roles(roles=["student"]), account)
        details = {"name": "Builder", "headline": "Student"}
        with self.assertRaises(HTTPException) as error:
            users.save_personal(users.Personal(**details, timezone="unknown-city"), account)
        self.assertEqual(error.exception.detail[0]["field"], "timezone")
        with database.db_session() as conn:
            self.assertEqual(users.profile(conn, self.user)["step"], 2)
        users.save_personal(users.Personal(**details, timezone="Asia/Kolkata"), account)
        with database.db_session() as conn:
            saved = users.profile(conn, self.user)
            self.assertEqual(saved["step"], 3)
            self.assertEqual(saved["details"]["personal"]["timezone"], "Asia/Kolkata")
