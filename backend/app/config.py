import os
from urllib.parse import urlsplit

from dotenv import load_dotenv

load_dotenv()


def app_origin() -> str:
    return os.getenv("COHERTIA_ORIGIN", "http://localhost:5173").rstrip("/")


def secure_cookies() -> bool:
    return urlsplit(app_origin()).scheme == "https"


def validate_config() -> None:
    origin = urlsplit(app_origin())
    if (origin.scheme not in {"http", "https"} or not origin.hostname or origin.username
            or origin.password or origin.path or origin.query or origin.fragment):
        raise RuntimeError("COHERTIA_ORIGIN must be an HTTP origin without a path")
    if origin.scheme != "https" and origin.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError("Cohertia requires HTTPS outside loopback development")
