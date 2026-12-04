import json
import os

from . import config
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Generator

DB_PATH = Path(os.getenv("COHERTIA_DB", str(Path(__file__).resolve().parent.parent / "cohertia-live.db")))


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or DB_PATH
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Generator[sqlite3.Connection, None, None]:
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def journal_mode(version: tuple[int, ...] = sqlite3.sqlite_version_info) -> str:
    # SQLite documents a WAL-reset corruption race in older builds.
    fixed = version >= (3, 51, 3) or (3, 50, 7) <= version < (3, 51, 0) or (3, 44, 6) <= version < (3, 45, 0)
    return "WAL" if fixed else "DELETE"


def init_db(db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute(f"PRAGMA journal_mode={journal_mode()}").fetchone()
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                headline TEXT NOT NULL,
                bio TEXT NOT NULL,
                location TEXT NOT NULL,
                country TEXT NOT NULL,
                timezone_offset REAL NOT NULL,
                availability_hours INTEGER NOT NULL,
                active_window TEXT NOT NULL,
                communication_style TEXT NOT NULL,
                working_style TEXT NOT NULL,
                leadership_preference TEXT NOT NULL,
                collaboration_preference TEXT NOT NULL,
                experience_years REAL NOT NULL,
                career_ambitions TEXT NOT NULL,
                domain_interests_json TEXT NOT NULL,
                skills_json TEXT NOT NULL,
                employment_prefs_json TEXT NOT NULL,
                integrations_json TEXT NOT NULL,
                past_achievements_json TEXT NOT NULL,
                visibility_settings_json TEXT NOT NULL,
                collaboration_score REAL NOT NULL DEFAULT 0.85,
                reliability_score REAL NOT NULL DEFAULT 0.88,
                skill_history_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS collaboration_edges (
                user_a TEXT NOT NULL,
                user_b TEXT NOT NULL,
                projects_together INTEGER NOT NULL DEFAULT 1,
                success_score REAL NOT NULL DEFAULT 0.85,
                notes TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (user_a, user_b)
            );

            CREATE TABLE IF NOT EXISTS hackathons (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                organizer TEXT NOT NULL,
                sponsor TEXT,
                kind TEXT NOT NULL,
                domain TEXT NOT NULL,
                description TEXT NOT NULL,
                problem_statement TEXT NOT NULL,
                required_tracks_json TEXT NOT NULL,
                desired_skills_json TEXT NOT NULL,
                prize_pool TEXT NOT NULL,
                deadline TEXT NOT NULL,
                team_size_min INTEGER NOT NULL DEFAULT 3,
                team_size_max INTEGER NOT NULL DEFAULT 5,
                is_external INTEGER NOT NULL DEFAULT 0,
                external_url TEXT,
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS teams (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                tagline TEXT NOT NULL,
                hackathon_id TEXT,
                project_title TEXT NOT NULL,
                project_summary TEXT NOT NULL,
                project_type TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                formation_rationale_json TEXT NOT NULL DEFAULT '{}',
                collective_skills_json TEXT NOT NULL DEFAULT '[]',
                collaboration_score REAL NOT NULL DEFAULT 0.86,
                delivery_score REAL NOT NULL DEFAULT 0.85,
                availability_status TEXT NOT NULL DEFAULT 'open_to_opportunities',
                github_repo TEXT,
                demo_url TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS team_members (
                team_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                role_in_team TEXT NOT NULL,
                joined_at TEXT NOT NULL,
                PRIMARY KEY (team_id, user_id),
                FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS team_tasks (
                id TEXT PRIMARY KEY,
                team_id TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                assignee_id TEXT,
                category TEXT NOT NULL,
                complexity INTEGER NOT NULL DEFAULT 3,
                status TEXT NOT NULL DEFAULT 'todo',
                due_date TEXT,
                evidence_url TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS team_milestones (
                id TEXT PRIMARY KEY,
                team_id TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                target_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'in_progress',
                progress_pct INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS team_messages (
                id TEXT PRIMARY KEY,
                team_id TEXT NOT NULL,
                sender_id TEXT NOT NULL,
                sender_name TEXT NOT NULL,
                channel TEXT NOT NULL DEFAULT 'general',
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS team_docs (
                id TEXT PRIMARY KEY,
                team_id TEXT NOT NULL,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                author_id TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS project_submissions (
                id TEXT PRIMARY KEY,
                team_id TEXT NOT NULL,
                hackathon_id TEXT,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                repo_url TEXT NOT NULL,
                demo_url TEXT,
                reproducibility_score REAL NOT NULL DEFAULT 0.0,
                functionality_score REAL NOT NULL DEFAULT 0.0,
                submitted_at TEXT NOT NULL,
                FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS peer_evaluations (
                id TEXT PRIMARY KEY,
                team_id TEXT NOT NULL,
                evaluator_id TEXT NOT NULL,
                evaluatee_id TEXT NOT NULL,
                technical_rating REAL NOT NULL,
                collaboration_rating REAL NOT NULL,
                non_coding_rating REAL NOT NULL,
                communication_rating REAL NOT NULL,
                feedback TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS skill_evidence (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                skill_name TEXT NOT NULL,
                source_type TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                artifact_url TEXT,
                is_non_coding INTEGER NOT NULL DEFAULT 0,
                metrics_json TEXT NOT NULL DEFAULT '{}',
                quality_score REAL NOT NULL,
                confidence REAL NOT NULL,
                anomaly_flags_json TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'verified',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS assessment_disputes (
                id TEXT PRIMARY KEY,
                evidence_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                reason TEXT NOT NULL,
                supporting_context TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending_review',
                reviewer_notes TEXT,
                resolution TEXT,
                created_at TEXT NOT NULL,
                resolved_at TEXT,
                FOREIGN KEY (evidence_id) REFERENCES skill_evidence(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS opportunities (
                id TEXT PRIMARY KEY,
                org_name TEXT NOT NULL,
                title TEXT NOT NULL,
                opportunity_type TEXT NOT NULL,
                target_mode TEXT NOT NULL,
                location TEXT NOT NULL,
                remote_policy TEXT NOT NULL,
                international_eligible INTEGER NOT NULL DEFAULT 1,
                salary_min INTEGER NOT NULL,
                salary_max INTEGER NOT NULL,
                currency TEXT NOT NULL DEFAULT 'USD',
                required_skills_json TEXT NOT NULL,
                preferred_skills_json TEXT NOT NULL,
                required_team_tracks_json TEXT NOT NULL DEFAULT '[]',
                min_experience_years REAL NOT NULL DEFAULT 0.0,
                domain TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS applications (
                id TEXT PRIMARY KEY,
                opportunity_id TEXT NOT NULL,
                applicant_type TEXT NOT NULL,
                user_id TEXT,
                team_id TEXT,
                status TEXT NOT NULL DEFAULT 'submitted',
                match_score REAL NOT NULL DEFAULT 0.0,
                explanation_json TEXT NOT NULL DEFAULT '{}',
                cover_note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS team_recruitment_offers (
                id TEXT PRIMARY KEY,
                opportunity_id TEXT,
                org_name TEXT NOT NULL,
                title TEXT NOT NULL,
                engagement_type TEXT NOT NULL,
                team_id TEXT NOT NULL,
                compensation TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'awaiting_member_consent',
                member_consents_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id TEXT PRIMARY KEY,
                event_type TEXT NOT NULL,
                actor TEXT NOT NULL,
                target_id TEXT NOT NULL,
                summary TEXT NOT NULL,
                details_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );
            """
        )

    with db_session(db_path) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY)")
        for migration in sorted(Path(__file__).with_name("migrations").glob("*.sql")):
            conn.execute("BEGIN IMMEDIATE")
            if not conn.execute("SELECT 1 FROM schema_migrations WHERE version = ?", (migration.name,)).fetchone():
                statement = ""
                for line in migration.read_text().splitlines():
                    statement += line + "\n"
                    if sqlite3.complete_statement(statement):
                        conn.execute(statement)
                        statement = ""
                conn.execute("INSERT INTO schema_migrations VALUES (?)", (migration.name,))
            conn.commit()


def jloads(val: str | None, default: Any = None) -> Any:
    if not val:
        return default if default is not None else {}
    return json.loads(val)


def jdumps(val: Any) -> str:
    return json.dumps(val)
