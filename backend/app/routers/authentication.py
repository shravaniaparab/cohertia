import logging
import os
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, StringConstraints

from ..auth import (
    Account, COOKIE, SESSION_IDLE, check_password, create_account, create_session, is_recent_auth, passwords,
    rate_limit, timestamp, token_hash,
)
from ..config import app_origin, secure_cookies
from ..database import db_session, jloads
from ..services.workspaces import workspace_state

router = APIRouter(prefix="/api/auth", tags=["authentication"])
logger = logging.getLogger(__name__)
Password = Annotated[str, StringConstraints(min_length=12, max_length=128)]


class EmailInput(BaseModel):
    email: EmailStr


class Credentials(EmailInput):
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class Registration(EmailInput):
    password: Password


class TokenInput(BaseModel):
    token: Annotated[str, StringConstraints(min_length=20, max_length=150)]


class ResetInput(TokenInput):
    password: Password


class DeleteInput(BaseModel):
    confirmation: Literal["DELETE"]
    password: Annotated[str, StringConstraints(max_length=128)] = ""


def send_link(email: str, purpose: str, token: str) -> None:
    host = os.getenv("COHERTIA_SMTP_HOST")
    sender = os.getenv("COHERTIA_SMTP_FROM")
    if not host or not sender:
        raise HTTPException(503, "Email delivery is unavailable. Please try again later.")
    subject = "Verify your Cohertia email" if purpose == "verify" else "Reset your Cohertia password"
    route = "verify" if purpose == "verify" else "reset"
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = email
    message.set_content(f"{subject}\n\n{app_origin()}/#{route}/{token}\n\nIf you did not request this, you can ignore this email.")
    try:
        mode = os.getenv("COHERTIA_SMTP_TLS", "starttls")
        if mode not in {"starttls", "ssl", "local"} or (mode == "local" and host not in {"localhost", "127.0.0.1", "::1"}):
            raise ValueError("Invalid SMTP transport")
        port = int(os.getenv("COHERTIA_SMTP_PORT", "465" if mode == "ssl" else "587"))
        tls = ssl.create_default_context() if mode != "local" else None
        connection = smtplib.SMTP_SSL(host, port, timeout=8, context=tls) if mode == "ssl" else smtplib.SMTP(host, port, timeout=8)
        with connection as smtp:
            if mode == "starttls":
                smtp.starttls(context=tls)
            if username := os.getenv("COHERTIA_SMTP_USER"):
                smtp.login(username, os.getenv("COHERTIA_SMTP_PASSWORD", ""))
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException, ValueError):
        logger.warning("Cohertia transactional email delivery failed")
        raise HTTPException(503, "Email delivery is unavailable. Please try again later.") from None


def issue_link(user_id: str, email: str, purpose: str) -> None:
    raw = secrets.token_urlsafe(32)
    digest = token_hash(raw)
    with db_session() as conn:
        conn.execute("DELETE FROM auth_tokens WHERE expires_at <= ?", (timestamp(),))
        conn.execute("INSERT INTO auth_tokens VALUES (?,?,?,?)", (digest, user_id, purpose, timestamp() + (86400 if purpose == "verify" else 1800)))
    try:
        send_link(email, purpose, raw)
    except HTTPException:
        with db_session() as conn:
            conn.execute("DELETE FROM auth_tokens WHERE token_hash=?", (digest,))
        raise


def consume_link(conn, raw: str, purpose: str):
    row = conn.execute(
        "DELETE FROM auth_tokens WHERE token_hash=? AND purpose=? AND expires_at>? RETURNING user_id",
        (token_hash(raw), purpose, timestamp()),
    ).fetchone()
    if row is None:
        raise HTTPException(400, "This link is invalid or has expired. Request a new one.")
    conn.execute("DELETE FROM auth_tokens WHERE user_id=? AND purpose=?", (row["user_id"], purpose))
    return row["user_id"]


@router.post("/register", status_code=202)
def register(payload: Registration, request: Request):
    email = payload.email.casefold()
    rate_limit(request, "register", 8, email)
    encoded = passwords.hash(payload.password)
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        account = conn.execute("SELECT user_id,verified_at FROM accounts WHERE email=?", (email,)).fetchone()
        user_id = account["user_id"] if account else create_account(conn, email, encoded)
    if account is None or account["verified_at"] is None:
        issue_link(user_id, email, "verify")
    return {"message": "If this address can be registered, a verification email has been sent."}


@router.post("/login")
def login(payload: Credentials, request: Request, response: Response):
    email = payload.email.casefold()
    rate_limit(request, "login", 15, email)
    with db_session() as conn:
        account = conn.execute("SELECT * FROM accounts WHERE email=?", (email,)).fetchone()
    stored = account["password_hash"] if account else None
    if not check_password(stored, payload.password):
        raise HTTPException(401, "The email or password is incorrect.")
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        current = conn.execute("SELECT password_hash FROM accounts WHERE user_id=?", (account["user_id"],)).fetchone()
        if not current or current["password_hash"] != stored:
            raise HTTPException(401, "Please sign in again.")
        if old := request.cookies.get(COOKIE):
            conn.execute("DELETE FROM auth_sessions WHERE token_hash=?", (token_hash(old),))
        create_session(conn, response, account["user_id"])
    return {"verified": account["verified_at"] is not None}


@router.post("/logout")
def logout(request: Request, response: Response):
    if raw := request.cookies.get(COOKIE):
        with db_session() as conn:
            conn.execute("DELETE FROM auth_sessions WHERE token_hash=?", (token_hash(raw),))
    response.delete_cookie(COOKIE, path="/", secure=secure_cookies(), httponly=True, samesite="lax")
    return {"message": "Signed out."}


@router.post("/renew")
def renew(account: Account, response: Response):
    if account["expires_at"] == account["hard_expires_at"] or account["expires_at"] - timestamp() > SESSION_IDLE - 86400:
        return {"expires_at": account["expires_at"]}
    with db_session() as conn:
        deleted = conn.execute("DELETE FROM auth_sessions WHERE token_hash=?", (account["token_hash"],))
        if not deleted.rowcount:
            raise HTTPException(401, "Please sign in again.")
        create_session(conn, response, account["user_id"], account["hard_expires_at"])
    return {"expires_at": min(timestamp() + SESSION_IDLE, account["hard_expires_at"])}


@router.post("/resend", status_code=202)
def resend(payload: EmailInput, request: Request):
    email = payload.email.casefold()
    rate_limit(request, "resend", 5, email)
    with db_session() as conn:
        account = conn.execute("SELECT user_id FROM accounts WHERE email=? AND verified_at IS NULL", (email,)).fetchone()
    if account:
        issue_link(account["user_id"], email, "verify")
    return {"message": "If verification is pending, a new link has been sent."}


@router.post("/verify")
def verify(payload: TokenInput, request: Request, account: Account):
    rate_limit(request, "verify", 20)
    with db_session() as conn:
        user_id = consume_link(conn, payload.token, "verify")
        if user_id != account["user_id"]:
            raise HTTPException(403, "Sign in with the account that requested this link.")
        conn.execute("UPDATE accounts SET verified_at=? WHERE user_id=? AND verified_at IS NULL", (timestamp(), user_id))
    return {"message": "Email verified. You can now sign in."}


@router.post("/forgot", status_code=202)
def forgot(payload: EmailInput, request: Request):
    email = payload.email.casefold()
    rate_limit(request, "forgot", 5, email)
    with db_session() as conn:
        account = conn.execute("SELECT user_id FROM accounts WHERE email=? AND verified_at IS NOT NULL", (email,)).fetchone()
    if account:
        issue_link(account["user_id"], email, "reset")
    return {"message": "If the address belongs to a verified account, a reset link has been sent."}


@router.post("/reset")
def reset(payload: ResetInput, request: Request):
    rate_limit(request, "reset", 15)
    encoded = passwords.hash(payload.password)
    with db_session() as conn:
        user_id = consume_link(conn, payload.token, "reset")
        conn.execute("UPDATE accounts SET password_hash=? WHERE user_id=?", (encoded, user_id))
        conn.execute("DELETE FROM auth_sessions WHERE user_id=?", (user_id,))
    return {"message": "Password updated. Sign in with your new password."}


@router.get("/me")
def me(account: Account):
    with db_session() as conn:
        details = conn.execute("SELECT * FROM profile_details WHERE user_id=?", (account["user_id"],)).fetchone()
        user = conn.execute("SELECT name FROM users WHERE id=?", (account["user_id"],)).fetchone()
        providers = [
            row["provider"]
            for row in conn.execute("SELECT provider FROM external_accounts WHERE user_id=? ORDER BY provider", (account["user_id"],))
        ]
    return {
        "id": account["user_id"],
        "name": user["name"],
        "email": account["email"],
        "verified": account["verified_at"] is not None,
        "roles": jloads(details["roles_json"], []),
        "onboarding_step": details["step"],
        **workspace_state(account, details),
        "recruiter_status": account["recruiter_status"],
        "reviewer": bool(account["reviewer"]),
        "has_password": bool(account["password_hash"]),
        "connected_providers": providers,
        "recent_auth": is_recent_auth(account),
        "expires_at": account["expires_at"],
        "session_max_expires_at": account["hard_expires_at"],
    }


@router.delete("/account")
def delete_account(payload: DeleteInput, account: Account, request: Request, response: Response):
    user_id = account["user_id"]
    rate_limit(request, "delete", 8, user_id)
    if account["password_hash"] and not check_password(account["password_hash"], payload.password):
        raise HTTPException(403, "Enter your current password to delete the account.")
    if not account["password_hash"] and not is_recent_auth(account):
        raise HTTPException(403, "Verify your identity with your connected sign-in provider before deleting your account.")
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("""UPDATE team_proposals SET status='cancelled' WHERE status='pending'
                        AND id IN (SELECT proposal_id FROM proposal_members WHERE user_id=?)""", (user_id,))
        conn.execute("""UPDATE team_recruitment_offers SET status='cancelled' WHERE status='awaiting_member_consent'
                        AND team_id IN (SELECT team_id FROM team_members WHERE user_id=?)""", (user_id,))
        conn.execute("DELETE FROM team_recruitment_offers WHERE id IN (SELECT id FROM organisation_team_offers WHERE publisher_id=?)", (user_id,))
        conn.execute("""UPDATE hackathons SET organizer='Former member'
                        WHERE id IN (SELECT p.hackathon_id FROM published_challenges p WHERE p.publisher_id=? AND
                            (p.source='community' OR (p.source='external' AND NOT EXISTS (SELECT 1 FROM hackathon_metadata m WHERE m.hackathon_id=p.hackathon_id))))""", (user_id,))
        conn.execute("""UPDATE hackathons SET status='closed' WHERE id IN (SELECT p.hackathon_id FROM published_challenges p
                        JOIN hackathon_metadata m ON m.hackathon_id=p.hackathon_id WHERE p.publisher_id=? AND p.source='organisation')""", (user_id,))
        conn.execute("DELETE FROM recruiter_shortlists WHERE target_type='candidate' AND target_id=?", (user_id,))
        conn.execute("DELETE FROM applications WHERE user_id=?", (user_id,))
        conn.execute("DELETE FROM team_messages WHERE sender_id=?", (user_id,))
        conn.execute("DELETE FROM team_docs WHERE author_id=?", (user_id,))
        conn.execute("DELETE FROM peer_evaluations WHERE evaluator_id=? OR evaluatee_id=?", (user_id,user_id))
        conn.execute("UPDATE team_tasks SET assignee_id=NULL WHERE assignee_id=?", (user_id,))
        conn.execute("DELETE FROM project_uploads WHERE user_id=?", (user_id,))
        conn.execute("DELETE FROM opportunities WHERE id IN (SELECT opportunity_id FROM published_opportunities WHERE publisher_id=?)", (user_id,))
        conn.execute("DELETE FROM users WHERE id=?", (user_id,))
        conn.execute("UPDATE teams SET status='archived' WHERE status='active' AND id NOT IN (SELECT team_id FROM team_members)")
    response.delete_cookie(COOKIE, path="/", secure=secure_cookies(), httponly=True, samesite="lax")
    return {"message": "Account deleted."}
