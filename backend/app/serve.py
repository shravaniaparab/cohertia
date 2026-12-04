"""Start the production server with persistent storage and restricted proxy trust."""

import ipaddress
import os
import uvicorn

from .config import production_mode, production_storage, validate_config


def configure_storage() -> None:
    directory, database = production_storage()
    directory.mkdir(mode=0o700, exist_ok=True)
    if os.name == "posix" and os.geteuid() == 0:
        import grp
        import pwd

        user = pwd.getpwnam("cohertia")
        group = grp.getgrnam("cohertia")
        os.chown(directory, user.pw_uid, group.gr_gid)
        os.setgroups([])
        os.setgid(group.gr_gid)
        os.setuid(user.pw_uid)
    if not os.access(directory, os.W_OK) or (database.exists() and not os.access(database, os.R_OK | os.W_OK)):
        raise RuntimeError("The Cohertia service account must be able to read and write its database volume.")


def proxy_allowlist() -> str:
    value = os.getenv("COHERTIA_TRUSTED_PROXIES", "").strip()
    entries = [item.strip() for item in value.split(",") if item.strip()]
    if any(ipaddress.ip_network(entry, strict=False).prefixlen == 0 for entry in entries):
        raise ValueError("Specify trusted proxy addresses or bounded networks.")
    return ",".join(entries)


def main() -> None:
    validate_config()
    if not production_mode():
        raise RuntimeError("The production server requires COHERTIA_ENV=production.")
    os.umask(0o077)
    configure_storage()
    uvicorn.run(
        "backend.app.main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "10000")),
        workers=1,
        proxy_headers=True,
        forwarded_allow_ips=proxy_allowlist(),
        access_log=False,
    )


if __name__ == "__main__":
    main()
