import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from backend.app import config, serve


class ProductionConfig(unittest.TestCase):
    def test_missing_mount_and_database_outside_mount_are_rejected(self):
        folder = Path(self.enterContext(TemporaryDirectory())).resolve()
        variables = {"COHERTIA_DATA_MOUNT": str(folder), "COHERTIA_DB": str(folder / "cohertia" / "test.db")}
        with patch.dict(os.environ, variables), patch.object(config, "is_mounted", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "not mounted"):
                config.production_storage()
        with patch.dict(os.environ, variables), patch.object(config, "is_mounted", return_value=True):
            self.assertEqual(config.production_storage()[0], folder / "cohertia")
            with patch.dict(os.environ, {"COHERTIA_DB": str(folder / "outside.db")}):
                with self.assertRaisesRegex(RuntimeError, "subdirectory"):
                    config.production_storage()

    def test_production_requires_https_tls_email_and_bounded_proxy_ranges(self):
        with patch.dict(os.environ, {"COHERTIA_ENV": "production", "COHERTIA_ORIGIN": "http://localhost"}):
            with self.assertRaisesRegex(RuntimeError, "HTTPS public origin"):
                config.validate_config()
        variables = {"COHERTIA_ENV": "production", "COHERTIA_ORIGIN": "", "RENDER_EXTERNAL_URL": "https://example.org",
                     "COHERTIA_SMTP_TLS": "local"}
        with patch.dict(os.environ, variables):
            self.assertEqual(config.app_origin(), "https://example.org")
            with self.assertRaisesRegex(RuntimeError, "encrypted SMTP"):
                config.validate_config()
        with patch.dict(os.environ, {"COHERTIA_TRUSTED_PROXIES": "0.0.0.0/0"}):
            with self.assertRaises(ValueError):
                serve.proxy_allowlist()
        with patch.dict(os.environ, {"COHERTIA_TRUSTED_PROXIES": " 10.0.0.0/24, 127.0.0.1 "}):
            self.assertEqual(serve.proxy_allowlist(), "10.0.0.0/24,127.0.0.1")

    def test_production_documentation_and_api_boundaries(self):
        folder = self.enterContext(TemporaryDirectory())
        env = {**os.environ, "COHERTIA_ENV": "production", "COHERTIA_ORIGIN": "https://example.org",
               "COHERTIA_DB": str(Path(folder) / "test.db"), "COHERTIA_SMTP_TLS": "starttls"}
        # Startup with a real mounted volume is exercised by the container job.
        operation = """
from fastapi.testclient import TestClient
from backend.app.database import init_db
from backend.app.main import app
init_db()
client = TestClient(app, base_url='https://example.org')
health = client.get('/api/health')
assert health.status_code == 200 and health.json()['status'] == 'ok'
assert health.headers['Strict-Transport-Security'].startswith('max-age=')
assert health.headers['Cache-Control'] == 'no-store'
assert client.get('/api/health', headers={'Host': 'different.example'}).status_code == 400
for path in ('/docs', '/redoc', '/openapi.json'):
    assert client.get(path).status_code == 404
assert client.post('/api/auth/logout', headers={'Origin': 'https://different.example'}).status_code == 403
assert client.post('/api/auth/logout', headers={'Content-Length': '6291457'}).status_code == 413
client.close()
"""
        result = subprocess.run([sys.executable, "-c", operation], env=env, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
