from datetime import datetime, timezone
import hashlib
import secrets
import time
from threading import BoundedSemaphore
from typing import Annotated
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Depends, HTTPException, Request, Response

from .config import secure_cookies
from .database import db_session
from .services.mail import enqueue, queue_notification

COOKIE = "cohertia_session"
SESSION_IDLE = 7 * 86400
SESSION_MAX = 30 * 86400
RECENT_AUTH_WINDOW = 600
passwords = PasswordHasher()
password_workers = BoundedSemaphore(2)
dummy_hash = passwords.hash(secrets.token_urlsafe(40))


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def timestamp() -> int:
    return int(time.time())


def token_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def new_id() -> str:
    return uuid4().hex


def is_recent_auth(account) -> bool:
    return timestamp() <= account["hard_expires_at"] - SESSION_MAX + RECENT_AUTH_WINDOW


def rate_limit(request: Request, action: str, budget: int, key: str = "", window: int = 900, *, include_ip: bool = True) -> None:
    address = request.client.host if request.client else "unknown"
    keys = [token_hash(f"{action}:ip:{address}")] if include_ip else []
    if key:
        keys.append(token_hash(f"{action}:account:{key}"))
    current = timestamp()
    with db_session() as conn:
        conn.execute("DELETE FROM auth_rate_limits WHERE expires_at <= ?", (current,))
        retry_after = 0
        for rate_key in keys:
            row = conn.execute(
                """INSERT INTO auth_rate_limits VALUES (?,1,?) ON CONFLICT(key)
                   DO UPDATE SET count = count + 1 RETURNING count,expires_at""",
                (rate_key, current + window),
            ).fetchone()
            if row["count"] > budget:
                retry_after = max(retry_after, row["expires_at"] - current)
    if retry_after:
        raise HTTPException(429, f"Please wait {retry_after} seconds before trying again.", headers={"Retry-After": str(retry_after)})


def create_account(conn, email: str, password_hash: str | None, verified: bool = False) -> str:
    user_id = new_id()
    created = now()
    conn.execute(
        """INSERT INTO users(id,name,headline,bio,location,country,timezone_offset,availability_hours,
           active_window,communication_style,working_style,leadership_preference,collaboration_preference,
           experience_years,career_ambitions,domain_interests_json,skills_json,employment_prefs_json,
           integrations_json,past_achievements_json,visibility_settings_json,collaboration_score,
           reliability_score,created_at,updated_at)
           VALUES (?,'','','','','',0,0,'00:00-00:00','balanced','rapid_iteration','specialist',
           'cross_functional_sprints',0,'','[]','[]','{}','{}','[]','{}',0,0,?,?)""",
        (user_id, created, created),
    )
    conn.execute(
        "INSERT INTO accounts(user_id,email,password_hash,verified_at,created_at) VALUES (?,?,?,?,?)",
        (user_id, email, password_hash, timestamp() if verified else None, timestamp()),
    )
    conn.execute("INSERT INTO profile_details(user_id) VALUES (?)", (user_id,))
    return user_id


def create_session(conn, response: Response, user_id: str, previous=None) -> None:
    raw = secrets.token_urlsafe(32)
    current = timestamp()
    conn.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (current,))
    hard = previous["hard_expires_at"] if previous else current + SESSION_MAX
    expires = min(current + SESSION_IDLE, hard)
    conn.execute(
        """INSERT INTO auth_sessions(token_hash,user_id,expires_at,hard_expires_at,session_id,created_at)
           VALUES (?,?,?,?,?,?)""",
        (token_hash(raw), user_id, expires, hard, previous["session_id"] if previous else new_id(),
         previous["created_at"] if previous else current),
    )
    response.set_cookie(COOKIE, raw, max_age=expires-current, httponly=True, secure=secure_cookies(), samesite="lax", path="/")


def session_account(request: Request):
    raw = request.cookies.get(COOKIE)
    if not raw:
        return None
    with db_session() as conn:
        return conn.execute(
            """SELECT a.*, s.token_hash, s.expires_at, s.hard_expires_at, s.session_id
               FROM auth_sessions s JOIN accounts a ON a.user_id=s.user_id
               WHERE s.token_hash=? AND s.expires_at > ?""",
            (token_hash(raw), timestamp()),
        ).fetchone()


def require_account(request: Request):
    account = session_account(request)
    if account is None:
        raise HTTPException(401, "Sign in to continue.")
    return account


def require_verified(account=Depends(require_account)):
    if account["verified_at"] is None:
        raise HTTPException(403, "Verify your email to continue.")
    return account


def require_recruiter(account=Depends(require_verified)):
    if account["recruiter_status"] != "approved":
        raise HTTPException(403, "Recruiter approval is required.")
    return account


def require_organiser(account=Depends(require_verified)):
    if account["organiser_status"] != "approved":
        raise HTTPException(403, "Organiser approval is required.")
    return account


def require_reviewer(account=Depends(require_verified)):
    if not account["reviewer"]:
        raise HTTPException(403, "Reviewer access is required.")
    return account


Account = Annotated[object, Depends(require_account)]
Verified = Annotated[object, Depends(require_verified)]
Recruiter = Annotated[object, Depends(require_recruiter)]
Organiser = Annotated[object, Depends(require_organiser)]
Reviewer = Annotated[object, Depends(require_reviewer)]


def check_password(stored: str | None, password: str) -> bool:
    if not password_workers.acquire(timeout=3):
        raise HTTPException(503, "Sign-in is busy. Try again shortly.")
    try:
        return passwords.verify(stored or dummy_hash, password) and stored is not None
    except VerificationError:
        return False
    finally:
        password_workers.release()


def hash_password(password: str) -> str:
    if not password_workers.acquire(timeout=3):
        raise HTTPException(503, "Account setup is busy. Try again shortly.")
    try:
        return passwords.hash(password)
    finally:
        password_workers.release()


def require_member(conn, team_id: str, user_id: str):
    member = conn.execute("SELECT * FROM team_members WHERE team_id=? AND user_id=?", (team_id, user_id)).fetchone()
    if member is None:
        raise HTTPException(404, "Team not found.")
    return member


def notify(conn, user_id: str, kind: str, message: str) -> None:
    conn.execute(
        "INSERT INTO notifications(id,user_id,kind,message,created_at) VALUES (?,?,?,?,?)",
        (new_id(), user_id, kind, message, now()),
    )
    queue_notification(conn, user_id, kind, message)


def security_notice(conn, user_id: str, kind: str, message: str) -> None:
    notify(conn, user_id, "security", message)
    enqueue(conn, kind, message, "settings", user_id=user_id)
