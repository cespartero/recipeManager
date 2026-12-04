"""Sign-in with a username and a 6-digit code from an authenticator app (TOTP, RFC 6238).

- The admin creates each user; the user scans a QR code into Microsoft/Google Authenticator.
- A code can be used once (replay protection) and 5 wrong codes lock the account for a while.
- A successful sign-in gives a random session token in an HttpOnly cookie; only its hash is stored.
- On a fresh install a one-time setup code is printed to the container log, and is needed to create the first admin.
"""
import contextvars
import hashlib
import io
import logging
import os
import secrets
import time
from datetime import datetime, timedelta

import pyotp
import qrcode
import qrcode.image.svg
from fastapi import HTTPException, Request, Response

from . import db

log = logging.getLogger("mealplanner.auth")

ISSUER = "Meal Planner"
COOKIE = "mp_session"
SESSION_DAYS = 90
MAX_FAILS = 5
LOCK_MINUTES = 10

_current = contextvars.ContextVar("current_user", default=None)
_setup_code: str | None = None


# ---------------------------------------------------------------- first-run setup

def needs_setup() -> bool:
    return db.one("SELECT COUNT(*) AS n FROM users WHERE is_admin = 1 AND active = 1 AND totp_enrolled = 1")["n"] == 0


def setup_code() -> str | None:
    """A fresh install prints a one-time code to the log; whoever creates the first admin must give it."""
    global _setup_code
    if not needs_setup():
        _setup_code = None
        return None
    if _setup_code is None:
        _setup_code = "-".join(secrets.token_hex(2).upper() for _ in range(3))
        bar = "=" * 64
        log.warning("\n%s\n  FIRST-TIME SETUP\n  Open the app and enter this setup code to create the admin:\n\n      %s\n%s", bar, _setup_code, bar)
    return _setup_code


def check_setup_code(code: str) -> bool:
    expected = setup_code()
    return bool(expected) and secrets.compare_digest(code.strip().upper(), expected)


# ---------------------------------------------------------------- authenticator

def new_secret() -> str:
    return pyotp.random_base32()


def enrolment(user: dict) -> dict:
    """What the user needs to add the account to their authenticator app."""
    uri = pyotp.TOTP(user["totp_secret"]).provisioning_uri(name=user["username"], issuer_name=ISSUER)
    img = qrcode.make(uri, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    buf = io.BytesIO()
    img.save(buf)
    secret = user["totp_secret"]
    return {
        "username": user["username"],
        "uri": uri,
        "secret": " ".join(secret[i:i + 4] for i in range(0, len(secret), 4)),
        "qr_svg": buf.getvalue().decode(),
    }


def _match_step(secret: str, code: str, last_step: int) -> int | None:
    """The 30-second time step the code belongs to (allowing one step of clock drift), if it's valid and unused."""
    code = "".join(ch for ch in code if ch.isdigit())
    if len(code) != 6:
        return None
    totp = pyotp.TOTP(secret)
    now = int(time.time()) // 30
    for step in (now, now - 1, now + 1):
        if step > last_step and secrets.compare_digest(totp.at(step * 30), code):
            return step
    return None


def verify(username: str, code: str) -> dict:
    """Check a username + code. Raises 401/423 with a message safe to show."""
    user = db.one("SELECT * FROM users WHERE username = ?", (username.strip(),))
    generic = HTTPException(401, "That username and code don't match. Check the code in your authenticator app and try again.")
    if not user or not user["active"]:
        time.sleep(0.4)
        raise generic
    if user["locked_until"] and user["locked_until"] > db.now():
        raise HTTPException(423, "Too many wrong codes. Wait a few minutes and try again.")
    step = _match_step(user["totp_secret"], code, user["last_step"])
    if step is None:
        fails = user["failed_attempts"] + 1
        locked = (datetime.now() + timedelta(minutes=LOCK_MINUTES)).isoformat(timespec="seconds") if fails >= MAX_FAILS else None
        db.execute("UPDATE users SET failed_attempts = ?, locked_until = ? WHERE id = ?", (0 if locked else fails, locked, user["id"]))
        time.sleep(0.4)
        if locked:
            raise HTTPException(423, f"Too many wrong codes. Try again in {LOCK_MINUTES} minutes.")
        raise generic
    db.execute(
        "UPDATE users SET last_step = ?, failed_attempts = 0, locked_until = NULL, totp_enrolled = 1, last_login = ? WHERE id = ?",
        (step, db.now(), user["id"]))
    return user


# ---------------------------------------------------------------- invite links

INVITE_HOURS = int(os.environ.get("INVITE_HOURS", "48"))
PUBLIC_URL = (os.environ.get("PUBLIC_URL") or "").strip().rstrip("/")


def base_url(request: Request) -> str:
    """Where people reach the app: PUBLIC_URL if set, else the address this request came in on."""
    return PUBLIC_URL or str(request.base_url).rstrip("/")


def create_invite(user_id: int, request: Request) -> dict:
    """A new one-time link for this user. Any earlier unused link stops working."""
    db.execute("DELETE FROM invites WHERE user_id = ?", (user_id,))
    token = secrets.token_urlsafe(24)
    expires = (datetime.now() + timedelta(hours=INVITE_HOURS)).isoformat(timespec="seconds")
    db.execute("INSERT INTO invites(token_hash, user_id, created_at, expires_at) VALUES(?,?,?,?)",
               (_hash(token), user_id, db.now(), expires))
    return {"url": f"{base_url(request)}/invite/{token}", "expires_at": expires, "hours": INVITE_HOURS,
            "public_url_set": bool(PUBLIC_URL)}


def invite_user(token: str) -> dict:
    """The user an unused, unexpired invite belongs to; 404 with a friendly message otherwise."""
    row = db.one("SELECT * FROM invites WHERE token_hash = ?", (_hash(token),))
    if not row:
        raise HTTPException(404, "This invite link isn't valid. Ask the app admin for a new one.")
    if row["used_at"]:
        raise HTTPException(410, "This invite link has already been used. Sign in with your username and authenticator code.")
    if row["expires_at"] < db.now():
        raise HTTPException(410, "This invite link has expired. Ask the app admin for a new one.")
    user = db.one("SELECT * FROM users WHERE id = ? AND active = 1", (row["user_id"],))
    if not user:
        raise HTTPException(404, "This invite link isn't valid. Ask the app admin for a new one.")
    return user


def use_invite(token: str):
    db.execute("UPDATE invites SET used_at = ? WHERE token_hash = ?", (db.now(), _hash(token)))


# ---------------------------------------------------------------- sessions

def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(response: Response, request: Request, user_id: int):
    token = secrets.token_urlsafe(32)
    expires = datetime.now() + timedelta(days=SESSION_DAYS)
    db.execute("INSERT INTO sessions(token_hash, user_id, created_at, expires_at, user_agent) VALUES(?,?,?,?,?)",
               (_hash(token), user_id, db.now(), expires.isoformat(timespec="seconds"), (request.headers.get("user-agent") or "")[:200]))
    secure = request.url.scheme == "https"
    response.set_cookie(COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True, samesite="lax", secure=secure, path="/")
    db.execute("DELETE FROM sessions WHERE expires_at < ?", (db.now(),))


def end_session(response: Response, request: Request):
    token = request.cookies.get(COOKIE)
    if token:
        db.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash(token),))
    response.delete_cookie(COOKIE, path="/")


def end_all_sessions(user_id: int):
    db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))


USER_SELECT = """
SELECT u.id, u.username, u.display_name, u.family_id, u.is_admin, u.active, f.name AS family_name
FROM users u LEFT JOIN families f ON f.id = u.family_id
"""


def user_from_request(request: Request) -> dict | None:
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    row = db.one(
        USER_SELECT + " JOIN sessions s ON s.user_id = u.id WHERE s.token_hash = ? AND s.expires_at > ? AND u.active = 1",
        (_hash(token), db.now()))
    return row


# ---------------------------------------------------------------- personal access tokens (MCP)

TOKEN_PREFIX = "mpat_"


def create_token(user_id: int, name: str) -> dict:
    token = TOKEN_PREFIX + secrets.token_urlsafe(32)
    tid = db.execute("INSERT INTO api_tokens(user_id, name, token_hash, hint, created_at) VALUES(?,?,?,?,?)",
                     (user_id, name.strip()[:60] or "AI tool", _hash(token), token[-4:], db.now()))
    return {"id": tid, "token": token}


def user_from_token(token: str) -> dict | None:
    token = (token or "").strip()
    if not token.startswith(TOKEN_PREFIX):
        return None
    row = db.one(USER_SELECT + ", api_tokens t WHERE t.user_id = u.id AND t.token_hash = ? AND u.active = 1", (_hash(token),))
    if row:
        db.execute("UPDATE api_tokens SET last_used = ? WHERE token_hash = ?", (db.now(), _hash(token)))
    return row


def set_current(user: dict):
    _current.set(user)


# ---------------------------------------------------------------- request guards

async def require_user(request: Request) -> dict:
    """Runs before every protected endpoint. Async so the user is visible to the endpoint's thread."""
    user = user_from_request(request)
    if not user:
        raise HTTPException(401, "Please sign in.")
    _current.set(user)
    request.state.user = user
    return user


def me() -> dict:
    user = _current.get()
    if not user:
        raise HTTPException(401, "Please sign in.")
    return user


def family_id() -> int:
    """The signed-in user's family; every plan, list and preference is scoped to it."""
    fid = me()["family_id"]
    if not fid:
        raise HTTPException(403, "Your account isn't in a family yet. Ask the app admin to add you to one.")
    return fid


def require_admin():
    if not me()["is_admin"]:
        raise HTTPException(403, "Only the app admin can do that.")
