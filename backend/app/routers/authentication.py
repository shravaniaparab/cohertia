import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, StringConstraints

from ..auth import (
    Account, COOKIE, SESSION_IDLE, check_password, create_account, create_session, is_recent_auth, passwords,
    rate_limit, session_account, timestamp, token_hash,
)
from ..config import app_origin, secure_cookies
from ..database import db_session, jloads
from ..services.mail import PREFERENCES, enqueue, relay
from ..services.workspaces import workspace_state

router = APIRouter(prefix="/api/auth", tags=["authentication"])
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


class NotificationPreferences(BaseModel):
    collaboration: bool
    recruitment: bool
    deadlines: bool


class UnconfirmedDelivery(HTTPException):
    def __init__(self):
        super().__init__(503, "We couldn’t confirm that our email provider accepted the message. Try again shortly. If a link arrives, you can still open it.")


def send_link(email: str, purpose: str, token: str) -> None:
    subject = "Verify your Cohertia email" if purpose == "verify" else "Reset your Cohertia password"
    route = "verify" if purpose == "verify" else "reset"
    outcome = relay(email, subject, f"{subject}\n\n{app_origin()}/#{route}/{token}\n\nIf you did not request this, you can ignore this email.", purpose)
    if outcome == "unconfirmed":
        raise UnconfirmedDelivery()
    if outcome != "accepted":
        raise HTTPException(503, "Our email provider could not accept the message. Try again shortly or contact Cohertia support.")


def issue_link(user_id: str, email: str, purpose: str) -> bool:
    raw = secrets.token_urlsafe(32)
    digest = token_hash(raw)
    with db_session() as conn:
        conn.execute("DELETE FROM auth_tokens WHERE expires_at <= ?", (timestamp(),))
        inserted = conn.execute(
            """INSERT INTO auth_tokens(token_hash,user_id,purpose,expires_at,email)
               SELECT ?,user_id,?,?,email FROM accounts WHERE user_id=? AND email=?
               AND ((?='verify' AND verified_at IS NULL) OR (?='reset' AND verified_at IS NOT NULL))""",
            (digest, purpose, timestamp() + (86400 if purpose == "verify" else 1800), user_id, email, purpose, purpose),
        )
        if not inserted.rowcount:
            return False
    try:
        send_link(email, purpose, raw)
    except UnconfirmedDelivery:
        raise
    except HTTPException:
        with db_session() as conn:
            conn.execute("DELETE FROM auth_tokens WHERE token_hash=?", (digest,))
        raise
    return True


def consume_link(conn, raw: str, purpose: str):
    row = conn.execute(
        """DELETE FROM auth_tokens WHERE token_hash=? AND purpose=? AND expires_at>?
           AND (email IS NULL OR email=(SELECT a.email FROM accounts a WHERE a.user_id=auth_tokens.user_id))
           RETURNING user_id""",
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
    return {"message": "If verification is needed, check your inbox for the link. You can sign in to resend it."}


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
        if account["verified_at"]:
            enqueue(conn, "sign_in", "A password sign-in to your Cohertia account succeeded.", "settings", user_id=account["user_id"])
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
        previous = conn.execute("DELETE FROM auth_sessions WHERE token_hash=? AND expires_at>? RETURNING *",
                                (account["token_hash"], timestamp())).fetchone()
        if not previous:
            raise HTTPException(401, "Please sign in again.")
        create_session(conn, response, account["user_id"], previous)
    return {"expires_at": min(timestamp() + SESSION_IDLE, account["hard_expires_at"])}


@router.post("/resend", status_code=202)
def resend(payload: EmailInput, request: Request):
    email = payload.email.casefold()
    rate_limit(request, "resend", 5, email)
    with db_session() as conn:
        account = conn.execute("SELECT user_id FROM accounts WHERE email=? AND verified_at IS NULL", (email,)).fetchone()
    rate_limit(request, "resend-cooldown", 1, email, window=45, include_ip=False)
    if account and issue_link(account["user_id"], email, "verify"):
        session = session_account(request)
        if session and session["user_id"] == account["user_id"]:
            return {"message": "A new verification message was accepted by our email provider."}
    return {"message": "If verification is pending, check your inbox for a new link."}


@router.put("/unverified-email")
def change_unverified_email(payload: Credentials, account: Account, request: Request, response: Response):
    user_id = account["user_id"]
    email = payload.email.casefold()
    rate_limit(request, "unverified-email", 5, user_id)
    if account["verified_at"] is not None or not check_password(account["password_hash"], payload.password):
        raise HTTPException(403, "Enter your current password to change your unverified email.")
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        current = conn.execute("SELECT * FROM accounts WHERE user_id=?", (user_id,)).fetchone()
        if not current or current["verified_at"] is not None or current["password_hash"] != account["password_hash"]:
            raise HTTPException(409, "Your account changed. Sign in and try again.")
        if email == current["email"]:
            raise HTTPException(422, "Enter a different email address, or request a new link.")
        if conn.execute("SELECT 1 FROM accounts WHERE email=?", (email,)).fetchone():
            raise HTTPException(409, "That address is unavailable. Use a different email address.")
        conn.execute("UPDATE accounts SET email=? WHERE user_id=?", (email, user_id))
        conn.execute("DELETE FROM auth_tokens WHERE user_id=?", (user_id,))
        conn.execute("DELETE FROM auth_sessions WHERE user_id=?", (user_id,))
        create_session(conn, response, user_id)
    try:
        accepted = issue_link(user_id, email, "verify")
    except HTTPException:
        accepted = False
    return {"email": email, "accepted": bool(accepted)}


@router.post("/verify")
def verify(payload: TokenInput, request: Request, account: Account):
    rate_limit(request, "verify", 20)
    with db_session() as conn:
        user_id = consume_link(conn, payload.token, "verify")
        if user_id != account["user_id"]:
            raise HTTPException(403, "Sign in with the account that requested this link.")
        updated = conn.execute("UPDATE accounts SET verified_at=? WHERE user_id=? AND verified_at IS NULL", (timestamp(), user_id))
        if updated.rowcount:
            enqueue(conn, "welcome", "Welcome to Cohertia. Your email is verified and you can finish setting up your workspace.", "home", user_id=user_id)
    return {"message": "Email verified. You can now sign in."}


@router.post("/forgot", status_code=202)
def forgot(payload: EmailInput, request: Request):
    email = payload.email.casefold()
    rate_limit(request, "forgot", 5, email)
    with db_session() as conn:
        account = conn.execute("SELECT user_id FROM accounts WHERE email=? AND verified_at IS NOT NULL", (email,)).fetchone()
    if account:
        issue_link(account["user_id"], email, "reset")
    return {"message": "If the address belongs to a verified account, check your inbox for a reset link."}


@router.post("/reset")
def reset(payload: ResetInput, request: Request):
    rate_limit(request, "reset", 15)
    encoded = passwords.hash(payload.password)
    with db_session() as conn:
        user_id = consume_link(conn, payload.token, "reset")
        conn.execute("UPDATE accounts SET password_hash=? WHERE user_id=?", (encoded, user_id))
        conn.execute("DELETE FROM auth_sessions WHERE user_id=?", (user_id,))
        enqueue(conn, "password_change", "Your Cohertia password changed and existing sessions were signed out.", "login", user_id=user_id)
    return {"message": "Password updated. Sign in with your new password."}


@router.get("/sessions")
def sessions(account: Account):
    with db_session() as conn:
        return [dict(row) for row in conn.execute(
            """SELECT session_id AS id,created_at,expires_at,session_id=? AS current FROM auth_sessions
               WHERE user_id=? AND expires_at>? ORDER BY current DESC,created_at DESC""",
            (account["session_id"], account["user_id"], timestamp()),
        )]


@router.delete("/sessions/{session_id}", status_code=204)
def revoke_session(session_id: str, account: Account):
    if session_id == account["session_id"]:
        raise HTTPException(409, "Use Sign out to close your current session.")
    with db_session() as conn:
        revoked = conn.execute("DELETE FROM auth_sessions WHERE session_id=? AND user_id=?", (session_id, account["user_id"]))
        if revoked.rowcount and account["verified_at"]:
            enqueue(conn, "session_revoked", "A session was signed out from your Cohertia account settings.", "settings", user_id=account["user_id"])


@router.get("/notification-preferences")
def get_notification_preferences(account: Account):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM notification_preferences WHERE user_id=?", (account["user_id"],)).fetchone()
    return {key: bool(row and row[key]) for key in PREFERENCES}


@router.put("/notification-preferences")
def set_notification_preferences(value: NotificationPreferences, account: Account):
    with db_session() as conn:
        conn.execute("""INSERT INTO notification_preferences(user_id,collaboration,recruitment,deadlines)
                        VALUES (?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET collaboration=excluded.collaboration,
                        recruitment=excluded.recruitment,deadlines=excluded.deadlines""",
                     (account["user_id"], value.collaboration, value.recruitment, value.deadlines))
    return value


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
        if account["verified_at"] is not None:
            enqueue(conn, "account_deleted", "Your Cohertia account was deleted.", "", recipient=account["email"])
        conn.execute("UPDATE teams SET status='archived' WHERE status='active' AND id NOT IN (SELECT team_id FROM team_members)")
    response.delete_cookie(COOKIE, path="/", secure=secure_cookies(), httponly=True, samesite="lax")
    return {"message": "Account deleted."}
