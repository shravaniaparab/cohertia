import os
import socketserver
import tempfile
import unittest
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import auth, database
from backend.app.main import app
from backend.app.services import mail


class LocalSMTP(socketserver.StreamRequestHandler):
    def handle(self):
        self.wfile.write(b"220 localhost SMTP test relay\r\n")
        while line := self.rfile.readline():
            command = line.split(maxsplit=1)[0].upper()
            if command in (b"EHLO", b"HELO", b"MAIL"):
                self.wfile.write(b"250 OK\r\n")
            elif command == b"RCPT":
                self.wfile.write(b"550 Recipient rejected\r\n" if self.server.reject else b"250 OK\r\n")
            elif command == b"DATA":
                self.wfile.write(b"354 End with a dot\r\n")
                data = bytearray()
                while (chunk := self.rfile.readline()) and chunk != b".\r\n":
                    data.extend(chunk)
                self.server.messages.append(bytes(data))
                self.wfile.write(b"250 Accepted\r\n")
            elif command == b"QUIT":
                self.wfile.write(b"221 Bye\r\n")
                return


class AccountDelivery(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(database, "DB_PATH", Path(folder) / "accounts.db"))
        self.enterContext(patch.dict(os.environ, {"COHERTIA_SMTP_HOST": "", "COHERTIA_ORIGIN": "http://localhost"}))
        self.client = self.enterContext(TestClient(app, base_url="http://localhost"))

    def test_smtp_submission_refusal_and_link_rotation(self):
        server = self.enterContext(socketserver.TCPServer(("127.0.0.1", 0), LocalSMTP))
        server.reject, server.messages = True, []
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        self.enterContext(patch.dict(os.environ, {"COHERTIA_SMTP_HOST": "127.0.0.1", "COHERTIA_SMTP_TLS": "local",
                                                 "COHERTIA_SMTP_PORT": str(server.server_address[1]), "COHERTIA_SMTP_FROM": "no-reply@example.org"}))
        credentials = {"email": "builder@example.org", "password": "local test password"}
        registration = self.client.post("/api/auth/register", json=credentials)
        self.assertEqual(registration.status_code, 503, registration.text)
        self.assertFalse(server.messages)
        self.assertEqual(self.client.post("/api/auth/login", json=credentials).status_code, 200)
        server.reject = False
        self.assertEqual(self.client.post("/api/auth/resend", json={"email": credentials["email"]}).status_code, 202)
        limited = self.client.post("/api/auth/resend", json={"email": credentials["email"]})
        self.assertEqual(limited.status_code, 429)
        self.assertGreater(int(limited.headers["Retry-After"]), 0)
        token = server.messages[-1].split(b"#verify/", 1)[1].splitlines()[0].decode()
        updated = self.client.put("/api/auth/unverified-email", json={**credentials, "email": "updated@example.org"})
        self.assertTrue(updated.json()["accepted"], updated.text)
        self.assertEqual(self.client.get("/api/auth/me").json()["email"], "updated@example.org")
        self.assertEqual(self.client.post("/api/auth/verify", json={"token": token}).status_code, 400)
        new_token = server.messages[-1].split(b"#verify/", 1)[1].splitlines()[0].decode()
        self.assertEqual(self.client.post("/api/auth/verify", json={"token": new_token}).status_code, 200)
        self.assertEqual(self.client.post("/api/auth/verify", json={"token": new_token}).status_code, 400)
        self.assertEqual(self.client.post("/api/auth/forgot", json={"email": "updated@example.org"}).status_code, 202)
        reset_token = server.messages[-1].split(b"#reset/", 1)[1].splitlines()[0].decode()
        new_password = "different test password"
        self.assertEqual(self.client.post("/api/auth/reset", json={"token": reset_token, "password": new_password}).status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        self.assertEqual(self.client.post("/api/auth/login", json={"email": "updated@example.org", "password": new_password}).status_code, 200)
        with database.db_session() as conn:
            self.assertEqual([row[0] for row in conn.execute("SELECT outcome FROM mail_attempts ORDER BY id")],
                             ["rejected", "accepted", "accepted", "accepted"])
            self.assertEqual({row[0] for row in conn.execute("SELECT kind FROM mail_outbox")}, {"welcome", "password_change", "sign_in"})

    def test_sessions_and_opt_in_notifications(self):
        email, password = "verified@example.org", "synthetic session password"
        with database.db_session() as conn:
            user_id = auth.create_account(conn, email, auth.passwords.hash(password), verified=True)
        second = self.enterContext(TestClient(app, base_url="http://localhost"))
        for client in (self.client, second):
            self.assertEqual(client.post("/api/auth/login", json={"email": email, "password": password}).status_code, 200)
        sessions = self.client.get("/api/auth/sessions").json()
        self.assertEqual(len(sessions), 2)
        self.assertEqual(self.client.delete("/api/auth/sessions/" + sessions[0]["id"]).status_code, 409)
        self.assertEqual(self.client.delete("/api/auth/sessions/" + sessions[1]["id"]).status_code, 204)
        self.assertEqual(second.get("/api/auth/me").status_code, 401)
        self.assertTrue(any(item["kind"] == "security" for item in self.client.get("/api/notifications").json()))
        prefs = {"collaboration": True, "recruitment": False, "deadlines": True}
        self.assertEqual(self.client.put("/api/auth/notification-preferences", json=prefs).json(), prefs)
        self.assertEqual(self.client.get("/api/auth/notification-preferences").json(), prefs)
        with database.db_session() as conn:
            auth.notify(conn, user_id, "team", "A team has been formed.")
            auth.notify(conn, user_id, "offer", "A whole-team offer arrived.")
        with patch.object(mail, "relay", return_value="accepted") as relay:
            while mail.process_next():
                pass
        self.assertIn("team", [call.args[3] for call in relay.call_args_list])
        self.assertNotIn("offer", [call.args[3] for call in relay.call_args_list])

    def test_outbox_retries_temporary_refusal_and_rechecks_opt_in(self):
        with database.db_session() as conn:
            user_id = auth.create_account(conn, "opt-in@example.org", None, verified=True)
            conn.execute("INSERT INTO notification_preferences(user_id,collaboration) VALUES (?,1)", (user_id,))
            auth.notify(conn, user_id, "team", "Your team workspace is ready.")
        with patch.object(mail, "relay", return_value="temporary") as relay:
            self.assertTrue(mail.process_next())
            self.assertFalse(mail.process_next())
            self.assertEqual(relay.call_count, 1)
            with database.db_session() as conn:
                conn.execute("UPDATE mail_outbox SET available_at=0")
                conn.execute("UPDATE notification_preferences SET collaboration=0")
            self.assertTrue(mail.process_next())
            self.assertEqual(relay.call_count, 1)
        with database.db_session() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM mail_outbox").fetchone()[0], 0)
