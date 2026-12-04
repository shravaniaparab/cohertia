import base64
import hashlib
import os
import secrets
from typing import Literal
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
import httpx

from ..auth import COOKIE, create_account, create_session, is_recent_auth, rate_limit, security_notice, session_account, timestamp, token_hash
from ..config import app_origin, secure_cookies
from ..database import db_session, jdumps
from ..services.mail import enqueue

router = APIRouter(prefix="/api/auth", tags=["external accounts"])
Provider = Literal["google", "github"]
Intent = Literal["", "delete"]
ENDPOINTS = {
    "google": ("https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token", "openid email profile"),
    "github": ("https://github.com/login/oauth/authorize", "https://github.com/login/oauth/access_token", "read:user user:email"),
}
STATE_COOKIE = "cohertia_oauth"


def credentials(provider: str):
    prefix = f"COHERTIA_{provider.upper()}_CLIENT"
    return os.getenv(f"{prefix}_ID"), os.getenv(f"{prefix}_SECRET")


def redirect_uri(provider: str) -> str:
    return f"{app_origin()}/api/auth/oauth/{provider}/callback"


@router.get("/providers")
def providers():
    return {provider: all(credentials(provider)) for provider in ENDPOINTS}


@router.get("/oauth/{provider}/start")
def start(provider: Provider, request: Request, connect: bool = False, intent: Intent = ""):
    client_id, secret = credentials(provider)
    if not client_id or not secret:
        raise HTTPException(503, f"{provider.title()} authorization is unavailable.")
    rate_limit(request, f"oauth:{provider}", 20)
    account = session_account(request)
    requires_session = connect or intent == "delete"
    if requires_session and (not account or not account["verified_at"]):
        raise HTTPException(403, "Sign in with a verified account first.")
    if connect and not is_recent_auth(account):
        raise HTTPException(403, "Sign out and sign in again before connecting another provider.")
    # External linking or account-deletion reauthentication must be initiated from Cohertia.
    if requires_session and request.headers.get("sec-fetch-site") not in {None, "same-origin"}:
        raise HTTPException(403, "Open this action from Cohertia.")
    state = secrets.token_urlsafe(32)
    browser = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    with db_session() as conn:
        conn.execute("DELETE FROM oauth_states WHERE expires_at<=?", (timestamp(),))
        conn.execute(
            "INSERT INTO oauth_states(state_hash,provider,browser_hash,verifier,user_id,expires_at,intent) VALUES (?,?,?,?,?,?,?)",
            (token_hash(state), provider, token_hash(browser), verifier, account["user_id"] if requires_session else None, timestamp() + 600, intent),
        )
    auth_url, _, scope = ENDPOINTS[provider]
    params = dict(
        client_id=client_id,
        redirect_uri=redirect_uri(provider),
        response_type="code",
        scope=scope,
        state=state,
        code_challenge=challenge,
        code_challenge_method="S256",
    )
    if intent == "delete" and provider == "google":
        params["prompt"] = "select_account"
    url = f"{auth_url}?{urlencode(params)}"
    response = RedirectResponse(url, status_code=303)
    response.set_cookie(STATE_COOKIE, browser, max_age=600, httponly=True, secure=secure_cookies(), samesite="lax", path="/api/auth/oauth")
    return response


def github_identity(client: httpx.Client):
    user_response = client.get("https://api.github.com/user")
    emails_response = client.get("https://api.github.com/user/emails")
    user_response.raise_for_status()
    emails_response.raise_for_status()
    user = user_response.json()
    email = next((entry["email"] for entry in emails_response.json() if entry.get("primary") and entry.get("verified")), None)
    return str(user["id"]), email, user


def github_summary(client: httpx.Client, user: dict) -> dict:
    from ..services.github_integration import fetch_github_profile_summary

    return fetch_github_profile_summary(client, user)


def oauth_identity(provider: str, code: str, verifier: str, fetch_github: bool):
    client_id, secret = credentials(provider)
    with httpx.Client(timeout=8, headers={"Accept": "application/json"}) as client:
        token_response = client.post(ENDPOINTS[provider][1], data={
            "client_id": client_id, "client_secret": secret, "redirect_uri": redirect_uri(provider),
            "code": code, "code_verifier": verifier, "grant_type": "authorization_code",
        })
        token_response.raise_for_status()
        token = token_response.json().get("access_token")
        if not token:
            raise ValueError("Provider did not return access")
        client.headers["Authorization"] = f"Bearer {token}"
        if provider == "google":
            result = client.get("https://openidconnect.googleapis.com/v1/userinfo")
            result.raise_for_status()
            info = result.json()
            return info["sub"], info.get("email") if info.get("email_verified") is True else None, {}
        subject, email, user = github_identity(client)
        summary = {"username": user["login"], "url": user["html_url"]}
        if fetch_github:
            try:
                summary.update(github_summary(client, user))
            except (httpx.HTTPError, KeyError, TypeError, ValueError):
                summary["sync_error"] = True
        return subject, email, summary


@router.get("/oauth/{provider}/callback")
def callback(provider: Provider, request: Request, state: str = "", code: str = ""):
    response = RedirectResponse(f"{app_origin()}/#oauth-error", status_code=303)
    response.delete_cookie(STATE_COOKIE, path="/api/auth/oauth", secure=secure_cookies(), httponly=True, samesite="lax")
    browser = request.cookies.get(STATE_COOKIE)
    if not state or not code or not browser:
        return response
    with db_session() as conn:
        saved = conn.execute(
            """DELETE FROM oauth_states WHERE state_hash=? AND provider=? AND browser_hash=? AND expires_at>?
               RETURNING *""", (token_hash(state), provider, token_hash(browser), timestamp()),
        ).fetchone()
    if saved is None:
        return response
    current = session_account(request)
    intent = saved["intent"] if "intent" in saved.keys() else ""
    scoped_user = saved["user_id"]
    if scoped_user and (not current or current["user_id"] != scoped_user or not current["verified_at"]):
        return response
    if scoped_user and intent != "delete" and not is_recent_auth(current):
        return response
    try:
        subject, email, summary = oauth_identity(provider, code, saved["verifier"], provider == "github" and intent != "delete")
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        return response
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        created = False
        linked = conn.execute("SELECT user_id,summary_json FROM external_accounts WHERE provider=? AND subject=?", (provider, subject)).fetchone()
        if intent == "delete":
            if not linked or linked["user_id"] != scoped_user:
                response.headers["location"] = f"{app_origin()}/#settings?reauth=mismatch"
                return response
            if raw := request.cookies.get(COOKIE):
                conn.execute("DELETE FROM auth_sessions WHERE token_hash=?", (token_hash(raw),))
            create_session(conn, response, scoped_user)
            response.headers["location"] = f"{app_origin()}/#settings?confirm_delete=1"
            return response
        if scoped_user and (not conn.execute("SELECT 1 FROM accounts WHERE user_id=?", (scoped_user,)).fetchone()
                            or (linked and linked["user_id"] != scoped_user)):
            return response
        if linked:
            user_id = linked["user_id"]
        elif scoped_user:
            user_id = scoped_user
            if conn.execute("SELECT 1 FROM external_accounts WHERE user_id=? AND provider=?", (user_id, provider)).fetchone():
                return response
        else:
            if not email:
                response.headers["location"] = f"{app_origin()}/#oauth-email"
                return response
            email = email.casefold()
            if conn.execute("SELECT 1 FROM accounts WHERE email=?", (email,)).fetchone():
                response.headers["location"] = f"{app_origin()}/#oauth-existing"
                return response
            user_id = create_account(conn, email, None, verified=True)
            created = True
        if summary.get("sync_error") and linked:
            from ..database import jloads
            summary = {**jloads(linked["summary_json"]), **summary}
        conn.execute("""INSERT INTO external_accounts VALUES (?,?,?,?,?)
                        ON CONFLICT(provider,subject) DO UPDATE SET summary_json=excluded.summary_json""",
                     (provider, subject, user_id, jdumps(summary), timestamp()))
        if not scoped_user:
            if raw := request.cookies.get(COOKIE):
                conn.execute("DELETE FROM auth_sessions WHERE token_hash=?", (token_hash(raw),))
            create_session(conn, response, user_id)
            if created:
                enqueue(conn, "welcome", "Welcome to Cohertia. You can finish setting up your workspace now.", "home", user_id=user_id)
            else:
                security_notice(conn, user_id, "sign_in", f"A {provider.title()} sign-in to your Cohertia account succeeded.")
        elif not linked:
            security_notice(conn, user_id, "provider_connected", f"{provider.title()} was connected to your Cohertia account.")
    response.headers["location"] = f"{app_origin()}/#{'integration' if scoped_user else 'home'}"
    return response
