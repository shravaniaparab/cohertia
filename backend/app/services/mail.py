import logging
import os
import smtplib
import ssl
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from threading import Event
from uuid import uuid4

from ..config import app_origin
from ..database import db_session

logger = logging.getLogger(__name__)
PREFERENCES = ("collaboration", "recruitment", "deadlines")
NOTIFICATION_MAIL = {
    "proposal": ("collaboration", "team"),
    "team": ("collaboration", "team"),
    "task": ("collaboration", "projects"),
    "peer_review": ("collaboration", "projects"),
    "offer": ("recruitment", "team"),
    "individual_offer": ("recruitment", "notifications"),
    "recruitment": (None, "settings"),
    "organiser": (None, "settings"),
}


@dataclass(frozen=True)
class MailSettings:
    host: str
    port: int
    tls: str
    sender: str
    username: str
    password: str


def mail_settings() -> MailSettings | None:
    host = os.getenv("COHERTIA_SMTP_HOST", "").strip()
    sender = os.getenv("COHERTIA_SMTP_FROM", "").strip()
    if not host or not sender:
        return None
    mode = os.getenv("COHERTIA_SMTP_TLS", "starttls")
    if mode not in {"ssl", "starttls", "local"} or (mode == "local" and host not in {"127.0.0.1", "localhost", "::1"}):
        raise ValueError("Invalid SMTP TLS configuration.")
    port = int(os.getenv("COHERTIA_SMTP_PORT", "465" if mode == "ssl" else "587"))
    if not 1 <= port <= 65535:
        raise ValueError("Invalid SMTP port.")
    return MailSettings(host, port, mode, sender, os.getenv("COHERTIA_SMTP_USER", ""), os.getenv("COHERTIA_SMTP_PASSWORD", ""))


def record_attempt(kind: str, outcome: str) -> None:
    with db_session() as conn:
        conn.execute("INSERT INTO mail_attempts(kind,outcome,attempted_at) VALUES (?,?,?)", (kind, outcome, int(time.time())))
    if outcome != "accepted":
        logger.warning("Email relay outcome kind=%s status=%s", kind, outcome)


def relay(recipient: str, subject: str, body: str, kind: str, message_id: str | None = None) -> str:
    outcome = "unconfigured"
    smtp = None
    try:
        settings = mail_settings()
        if settings:
            message = EmailMessage()
            message["Subject"], message["From"], message["To"] = subject, settings.sender, recipient
            if message_id and settings.host.casefold() == "smtp.resend.com":
                message["Resend-Idempotency-Key"] = message_id
            message.set_content(body)
            context = ssl.create_default_context() if settings.tls != "local" else None
            if settings.tls == "ssl":
                smtp = smtplib.SMTP_SSL(settings.host, settings.port, timeout=5, context=context)
            else:
                smtp = smtplib.SMTP(settings.host, settings.port, timeout=5)
            if settings.tls == "starttls":
                smtp.starttls(context=context)
            if settings.username:
                smtp.login(settings.username, settings.password)
            refused = smtp.send_message(message)
            outcome = "rejected" if refused else "accepted"
    except smtplib.SMTPRecipientsRefused as error:
        outcome = smtp_result(next(iter(error.recipients.values()))[0]) if error.recipients else "rejected"
    except smtplib.SMTPResponseException as error:
        outcome = smtp_result(error.smtp_code)
    except (OSError, smtplib.SMTPServerDisconnected):
        outcome = "unconfirmed" if smtp else "temporary"
    except (ValueError, smtplib.SMTPException):
        outcome = "rejected"
    finally:
        if smtp:
            smtp.close()
    record_attempt(kind, outcome)
    return outcome


def smtp_result(code: int) -> str:
    return "temporary" if 400 <= code < 500 else "rejected"


def enqueue(conn, kind: str, message: str, destination: str, *, user_id: str | None = None,
            recipient: str | None = None, preference: str | None = None) -> None:
    current = int(time.time())
    conn.execute(
        """INSERT INTO mail_outbox(id,user_id,recipient,kind,message,destination,preference,available_at,expires_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (uuid4().hex, user_id, recipient, kind, message, destination, preference, current, current + 86400),
    )


def setting_enabled(conn, user_id: str, preference: str) -> bool:
    row = conn.execute("SELECT * FROM notification_preferences WHERE user_id=?", (user_id,)).fetchone()
    return bool(row and row[preference])


def queue_notification(conn, user_id: str, kind: str, message: str) -> None:
    if kind in NOTIFICATION_MAIL:
        preference, route = NOTIFICATION_MAIL[kind]
        if not preference or setting_enabled(conn, user_id, preference):
            enqueue(conn, kind, message, route, user_id=user_id, preference=preference)


def queue_deadlines() -> None:
    at = datetime.now(UTC)
    with db_session() as conn:
        conn.execute("DELETE FROM challenge_deadline_mail WHERE deadline < ?", ((at - timedelta(days=7)).isoformat(),))
        rows = conn.execute(
            """SELECT s.user_id,s.hackathon_id,m.registration_deadline FROM saved_challenges s
               JOIN notification_preferences p ON p.user_id=s.user_id AND p.deadlines=1
               JOIN hackathon_metadata m ON m.hackathon_id=s.hackathon_id
               JOIN hackathons h ON h.id=s.hackathon_id AND h.status='open'
               JOIN accounts a ON a.user_id=s.user_id AND a.verified_at IS NOT NULL
               WHERE m.moderation_status='approved' AND m.duplicate_of_id IS NULL
                 AND m.registration_deadline>? AND m.registration_deadline<=?
                 AND NOT EXISTS (SELECT 1 FROM challenge_deadline_mail sent WHERE sent.user_id=s.user_id
                      AND sent.hackathon_id=s.hackathon_id AND sent.deadline=m.registration_deadline)
               LIMIT 100""", (at.isoformat(), (at + timedelta(hours=24)).isoformat()),
        ).fetchall()
        for row in rows:
            result = conn.execute("INSERT INTO challenge_deadline_mail VALUES (?,?,?) ON CONFLICT DO NOTHING", tuple(row))
            if result.rowcount:
                enqueue(conn, "challenge_deadline", "Registration for a saved challenge closes within 24 hours.",
                        "challenges", user_id=row["user_id"], preference="deadlines")


def process_next() -> bool:
    current = int(time.time())
    with db_session() as conn:
        job = conn.execute(
            """UPDATE mail_outbox SET available_at=?, attempts=attempts+1
               WHERE id=(SELECT id FROM mail_outbox WHERE available_at<=? AND expires_at>? ORDER BY available_at,id LIMIT 1)
               RETURNING *""", (current + 120, current, current),
        ).fetchone()
        if job is None:
            return False
        recipient = job["recipient"]
        if job["user_id"]:
            account = conn.execute("SELECT email FROM accounts WHERE user_id=? AND verified_at IS NOT NULL", (job["user_id"],)).fetchone()
            recipient = account["email"] if account else None
            if job["preference"] and not setting_enabled(conn, job["user_id"], job["preference"]):
                recipient = None
    result = relay(
        recipient, "Cohertia account update" if job["preference"] is None else "Cohertia notification",
        f"{job['message']}\n\n{app_origin()}/#{job['destination']}\n",
        job["kind"], job["id"],
    ) if recipient else None
    with db_session() as conn:
        if result == "temporary" and job["attempts"] < 5:
            conn.execute("UPDATE mail_outbox SET available_at=? WHERE id=?",
                         (current + 60 * 2 ** (job["attempts"] - 1), job["id"]))
        else:
            conn.execute("DELETE FROM mail_outbox WHERE id=?", (job["id"],))
    return True


def run_outbox(stop: Event) -> None:
    while not stop.is_set():
        try:
            with db_session() as conn:
                current = int(time.time())
                conn.execute("DELETE FROM mail_outbox WHERE expires_at<=?", (current,))
                conn.execute("DELETE FROM mail_attempts WHERE attempted_at<?", (current - 30 * 86400,))
            queue_deadlines()
            for _ in range(20):
                if stop.is_set() or not process_next():
                    break
        except Exception:
            logger.error("Email queue processing failed. Pending notices will be revisited.")
        stop.wait(15)
