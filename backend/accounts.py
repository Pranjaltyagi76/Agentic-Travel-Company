"""Accounts: Google sign-in and the sessions that follow it.

Signing in uses Google's authorization code flow with PKCE. The login starts
here, Google sends the browser back to /api/auth/callback, and the backend
swaps the code for the person's Google id, email and name. It then sets a
session cookie: a random token whose hash is stored, so a database leak
doesn't hand out sessions, and signing out ends it at once.

Set GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and PUBLIC_URL (the site's address:
http://localhost:3000 locally, and on Vercel the production domain unless set).
Google must list PUBLIC_URL/api/auth/callback as an authorised redirect URI.
"""

import base64
import hashlib
import json
import os
import secrets
import time
import uuid
from dataclasses import dataclass
from typing import NamedTuple
from urllib.parse import urlencode

import requests

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}

SESSION_COOKIE = "ait_session"
LOGIN_COOKIE = "ait_login"
SESSION_SECONDS = 30 * 24 * 3600
LOGIN_SECONDS = 10 * 60


class SignInFailed(Exception):
    """Google didn't confirm who this is."""


class User(NamedTuple):
    user_id: str
    email: str
    name: str


@dataclass(frozen=True)
class GoogleConfig:
    client_id: str
    client_secret: str
    public_url: str

    @classmethod
    def from_env(cls):
        # Vercel names the production domain, without the scheme.
        domain = os.getenv("VERCEL_PROJECT_PRODUCTION_URL")
        default = f"https://{domain}" if domain else "http://localhost:3000"
        return cls(
            client_id=(os.getenv("GOOGLE_CLIENT_ID") or "").strip(),
            client_secret=(os.getenv("GOOGLE_CLIENT_SECRET") or "").strip(),
            public_url=(os.getenv("PUBLIC_URL") or default).strip().rstrip("/"),
        )

    @property
    def enabled(self):
        return bool(self.client_id and self.client_secret)

    @property
    def redirect_uri(self):
        return f"{self.public_url}/api/auth/callback"

    @property
    def secure(self):
        """Mark cookies Secure, except on a local http address."""
        return self.public_url.startswith("https://")


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def safe_next(path):
    """Only paths on this site, so the login can't send people elsewhere."""
    path = path or "/"
    if not path.startswith("/") or path.startswith("//") or "\\" in path:
        return "/"
    return path[:500]


def google_login_url(config, state, verifier):
    challenge = _b64url(hashlib.sha256(verifier.encode()).digest())
    return GOOGLE_AUTH_URL + "?" + urlencode({
        "client_id": config.client_id,
        "redirect_uri": config.redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "prompt": "select_account",
    })


def google_identity(config, code, verifier):
    """Swap the code Google sent back for (google id, email, name)."""
    try:
        response = requests.post(GOOGLE_TOKEN_URL, data={
            "code": code,
            "client_id": config.client_id,
            "client_secret": config.client_secret,
            "redirect_uri": config.redirect_uri,
            "grant_type": "authorization_code",
            "code_verifier": verifier,
        }, timeout=10)
        response.raise_for_status()
        token = response.json()["id_token"]
        # The token came straight from Google over TLS, in exchange for our
        # client secret, so its signature needn't be checked; its claims do.
        payload = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except Exception as exc:
        raise SignInFailed(type(exc).__name__) from None

    if (claims.get("iss") not in GOOGLE_ISSUERS
            or claims.get("aud") != config.client_id
            or float(claims.get("exp", 0)) < time.time()
            or not claims.get("sub")
            or not claims.get("email_verified")):
        raise SignInFailed("claims")
    email = str(claims.get("email") or "")
    return str(claims["sub"]), email, str(claims.get("name") or email)


class AccountStore:

    def __init__(self, db):
        self._db = db

        def create(conn):
            conn.execute(
                "CREATE TABLE IF NOT EXISTS users ("
                "user_id TEXT PRIMARY KEY, google_sub TEXT UNIQUE, "
                "email TEXT, name TEXT, created_at DOUBLE PRECISION)")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS sessions ("
                "token_hash TEXT PRIMARY KEY, user_id TEXT, "
                "expires_at DOUBLE PRECISION)")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS sessions_by_user "
                "ON sessions (user_id)")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS logins ("
                "state_hash TEXT PRIMARY KEY, verifier TEXT, next_path TEXT, "
                "expires_at DOUBLE PRECISION)")
        db.setup(create)

    # ── Signing in ────────────────────────────────────────────────────────

    def start_login(self, next_path):
        """A new login attempt; returns (state, PKCE verifier)."""
        now = time.time()
        self._db.execute("DELETE FROM logins WHERE expires_at < ?", (now,))
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        self._db.execute(
            "INSERT INTO logins (state_hash, verifier, next_path, expires_at) "
            "VALUES (?, ?, ?, ?)",
            (_hash(state), verifier, safe_next(next_path), now + LOGIN_SECONDS))
        return state, verifier

    def finish_login(self, state):
        """(verifier, next path) for a fresh attempt; each works only once."""
        key = _hash(state or "")
        rows = self._db.query(
            "SELECT verifier, next_path FROM logins "
            "WHERE state_hash = ? AND expires_at > ?", (key, time.time()))
        if not rows or not self._db.execute(
                "DELETE FROM logins WHERE state_hash = ?", (key,)):
            return None
        return rows[0]

    def upsert_user(self, google_sub, email, name):
        self._db.execute(
            "INSERT INTO users (user_id, google_sub, email, name, created_at) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT (google_sub) DO UPDATE SET "
            "email = excluded.email, name = excluded.name",
            (uuid.uuid4().hex, google_sub, email, name, time.time()))
        return self._db.query(
            "SELECT user_id FROM users WHERE google_sub = ?",
            (google_sub,))[0][0]

    # ── Sessions ──────────────────────────────────────────────────────────

    def new_session(self, user_id):
        token = secrets.token_urlsafe(32)
        now = time.time()
        self._db.execute("DELETE FROM sessions WHERE expires_at < ?", (now,))
        self._db.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) "
            "VALUES (?, ?, ?)", (_hash(token), user_id, now + SESSION_SECONDS))
        return token

    def user_for(self, token):
        if not token:
            return None
        rows = self._db.query(
            "SELECT u.user_id, u.email, u.name FROM sessions s "
            "JOIN users u ON u.user_id = s.user_id "
            "WHERE s.token_hash = ? AND s.expires_at > ?",
            (_hash(token), time.time()))
        return User(*rows[0]) if rows else None

    def end_session(self, token):
        self._db.execute(
            "DELETE FROM sessions WHERE token_hash = ?", (_hash(token or ""),))

    def prune(self):
        """Forget sessions and login attempts that have run out."""
        now = time.time()
        return (self._db.execute("DELETE FROM sessions WHERE expires_at < ?", (now,))
                + self._db.execute("DELETE FROM logins WHERE expires_at < ?", (now,)))

    def delete_user(self, user_id):
        self._db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        self._db.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
