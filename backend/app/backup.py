"""Create and verify SQLite snapshots while Cohertia is running."""

import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from .database import DB_PATH


def verify_snapshot(connection: sqlite3.Connection) -> None:
    if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Database integrity check failed.")
    if connection.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Database foreign key check failed.")
    if not connection.execute("SELECT 1 FROM schema_migrations LIMIT 1").fetchone():
        raise ValueError("No Cohertia migrations are recorded.")


def snapshot(source: Path, destination: Path) -> None:
    source = source.resolve(strict=True)
    destination = destination.resolve()
    if source == destination:
        raise ValueError("Choose a different path for the snapshot.")
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as current:
        descriptor = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(descriptor)
        try:
            with closing(sqlite3.connect(destination)) as backup:
                current.backup(backup, pages=128)
                verify_snapshot(backup)
        except BaseException:
            destination.unlink(missing_ok=True)
            raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["create", "check"])
    parser.add_argument("file", type=Path, help="A new snapshot filename or an existing snapshot to verify.")
    parser.add_argument("--source", type=Path, default=DB_PATH, help="The existing source database for create.")
    args = parser.parse_args()
    try:
        if args.action == "create":
            snapshot(args.source, args.file)
        else:
            with closing(sqlite3.connect(args.file.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as backup:
                verify_snapshot(backup)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Snapshot operation failed: {type(error).__name__}. Check filenames, permissions, and database integrity.\n")
    print("Cohertia database snapshot verified.")


if __name__ == "__main__":
    main()
