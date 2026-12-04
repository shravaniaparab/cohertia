import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

load_dotenv()


def production_mode() -> bool:
    return os.getenv("COHERTIA_ENV", "development") == "production"


def app_origin() -> str:
    fallback = os.getenv("RENDER_EXTERNAL_URL", "") if production_mode() else "http://localhost:5173"
    return (os.getenv("COHERTIA_ORIGIN", "") or fallback).rstrip("/")


def secure_cookies() -> bool:
    return urlsplit(app_origin()).scheme == "https"


def validate_config() -> None:
    if os.getenv("COHERTIA_ENV", "development") not in {"development", "production"}:
        raise RuntimeError("COHERTIA_ENV must be development or production.")
    origin = urlsplit(app_origin())
    if (origin.scheme not in {"http", "https"} or not origin.hostname or origin.username
            or origin.password or origin.path or origin.query or origin.fragment):
        raise RuntimeError("COHERTIA_ORIGIN must be an HTTP origin without a path")
    if origin.scheme != "https" and origin.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError("Cohertia requires HTTPS outside loopback development")
    if production_mode():
        if origin.scheme != "https":
            raise RuntimeError("Set an HTTPS public origin for production.")
        if os.getenv("COHERTIA_SMTP_TLS") == "local":
            raise RuntimeError("Production email must use encrypted SMTP.")


def is_mounted(directory: Path) -> bool:
    if directory.is_mount():
        return True
    mount_table = Path("/proc/self/mountinfo")
    if not mount_table.exists():
        return False
    mounted = {line.split()[4].replace(r"\040", " ") for line in mount_table.read_text().splitlines()}
    return str(directory) in mounted


def production_storage() -> tuple[Path, Path]:
    mount = Path(os.getenv("COHERTIA_DATA_MOUNT", ""))
    database = Path(os.getenv("COHERTIA_DB", ""))
    if not mount.is_absolute() or mount == Path(mount.anchor) or not database.is_absolute():
        raise RuntimeError("Set absolute COHERTIA_DATA_MOUNT and COHERTIA_DB paths for production.")
    mount = mount.resolve(strict=True)
    directory = mount / "cohertia"
    if not is_mounted(mount):
        raise RuntimeError("The configured Cohertia data volume is not mounted.")
    if database.parent != directory or directory.is_symlink() or database.is_symlink():
        raise RuntimeError("Place COHERTIA_DB directly in the cohertia subdirectory on the mounted volume.")
    return directory, database
