import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field

from backend import database as db

router = APIRouter(prefix="/auth", tags=["authentication"])

SESSION_COOKIE = "coatguard_session"
SESSION_HOURS = 12
PBKDF2_ITERATIONS = 600_000


def now_utc():
    return datetime.now(timezone.utc)


def hash_password(password: str, salt: bytes | None = None):
    salt = salt or secrets.token_bytes(16)
    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return salt.hex(), hashed.hex()


def verify_password(password: str, salt_hex: str, hash_hex: str):
    try:
        _, candidate = hash_password(password, bytes.fromhex(salt_hex))
        return hmac.compare_digest(candidate, hash_hex)
    except (ValueError, TypeError):
        return False


def token_hash(token: str):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def init_auth_db():
    with db.get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                display_name TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'inspector',
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
                    ON DELETE CASCADE
            )
        """)


init_auth_db()


class SignupInput(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=12, max_length=128)
    display_name: str = Field(..., min_length=1, max_length=80)


class LoginInput(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class ResetPasswordInput(BaseModel):
    email: EmailStr
    new_password: str = Field(..., min_length=12, max_length=128)


def public_user(row):
    return {
        "id": row["id"],
        "email": row["email"],
        "display_name": row["display_name"],
        "role": row["role"],
        "active": row["active"],
    }


def create_session(user_id: int, response: Response):
    token = secrets.token_urlsafe(32)
    created = now_utc()
    expires = created + timedelta(hours=SESSION_HOURS)

    with db.get_conn() as conn:
        conn.execute(
            """
            INSERT INTO sessions
                (token_hash, user_id, expires_at, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                token_hash(token),
                user_id,
                expires.isoformat(),
                created.isoformat(),
            ),
        )

    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        httponly=True,
        secure=os.getenv("COATGUARD_COOKIE_SECURE", "false").lower() == "true",
        samesite="lax",
        max_age=SESSION_HOURS * 60 * 60,
        path="/",
    )


def get_current_user(request: Request):
    token = request.cookies.get(SESSION_COOKIE)

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
        )

    with db.get_conn() as conn:
        row = conn.execute(
            """
            SELECT users.*
            FROM sessions
            JOIN users ON users.id = sessions.user_id
            WHERE sessions.token_hash = ?
              AND sessions.expires_at > ?
              AND users.active = 1
            """,
            (token_hash(token), now_utc().isoformat()),
        ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
        )

    return public_user(row)


@router.get("/status")
def auth_status():
    with db.get_conn() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

    return {"needs_setup": count == 0}


@router.post("/signup")
def signup(body: SignupInput, response: Response):
    email = str(body.email).strip().lower()
    display_name = body.display_name.strip()

    if not display_name:
        raise HTTPException(
            status_code=400,
            detail="Full name is required.",
        )

    salt, password_digest = hash_password(body.password)

    with db.get_conn() as conn:
        # Prevent two simultaneous first-admin registrations.
        conn.execute("BEGIN IMMEDIATE")

        count = conn.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

        if count != 0:
            raise HTTPException(
                status_code=403,
                detail="Administrator setup is already complete.",
            )

        cursor = conn.execute(
            """
            INSERT INTO users (
                email, display_name, password_salt,
                password_hash, role, active, created_at
            )
            VALUES (?, ?, ?, ?, 'admin', 1, ?)
            """,
            (
                email,
                display_name,
                salt,
                password_digest,
                now_utc().isoformat(),
            ),
        )

        user_id = cursor.lastrowid

    create_session(user_id, response)

    return {
        "user": {
            "id": user_id,
            "email": email,
            "display_name": display_name,
            "role": "admin",
            "active": 1,
        }
    }


def require_admin(request: Request):
    user = get_current_user(request)
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required.")
    return user


@router.get("/inspectors")
def list_inspectors(request: Request):
    require_admin(request)
    with db.get_conn() as conn:
        rows = conn.execute("SELECT * FROM users ORDER BY id").fetchall()
    return {"inspectors": [public_user(row) for row in rows]}


@router.post("/inspectors", status_code=201)
def create_inspector(body: SignupInput, request: Request):
    require_admin(request)
    email = str(body.email).strip().lower()
    name = body.display_name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Full name is required.")
    salt, digest = hash_password(body.password)
    try:
        with db.get_conn() as conn:
            conn.execute(
                "INSERT INTO users (email, display_name, password_salt, password_hash, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (email, name, salt, digest, now_utc().isoformat()),
            )
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="That email is already registered.")
    return {"message": "Inspector account created."}


@router.post("/reset-password")
def reset_password(body: ResetPasswordInput, request: Request):
    require_admin(request)
    email = str(body.email).strip().lower()
    salt, digest = hash_password(body.new_password)

    with db.get_conn() as conn:
        cur = conn.execute(
            """
            UPDATE users
            SET password_salt = ?, password_hash = ?
            WHERE email = ?
            """,
            (salt, digest, email),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="User not found.")
        conn.execute(
            "DELETE FROM sessions WHERE user_id = (SELECT id FROM users WHERE email = ?)",
            (email,),
        )

    _clear_login_failures(("acct", email))
    return {"message": "Password reset successfully."}


# Login throttling is process-local and bounded. For multi-worker or multi-host
# deployments, front this with a shared limiter/proxy; this store is not shared.
def _now() -> float:
    return time.time()


MAX_FAILURES = int(os.getenv("COATGUARD_MAX_LOGIN_FAILURES", "5"))
LOGIN_WINDOW_SECONDS = max(1, int(os.getenv("COATGUARD_LOGIN_WINDOW_SECONDS", "300")))
MAX_IP_LOGIN_FAILURES = int(os.getenv("COATGUARD_MAX_IP_LOGIN_FAILURES", "20"))
MAX_TRACKED_LOGIN_KEYS = max(2, int(os.getenv("COATGUARD_MAX_TRACKED_LOGIN_KEYS", "10000")))
WINDOW_SECONDS = LOGIN_WINDOW_SECONDS  # backwards-compatible alias
TRUSTED_PROXY_IPS = {
    ip.strip()
    for ip in os.getenv("COATGUARD_TRUSTED_PROXY_IPS", "").split(",")
    if ip.strip()
}

_LOGIN_FAILURES: dict[tuple[str, str], list[float]] = {}
_DUMMY_CREDENTIALS: tuple[str, str] | None = None


def _dummy_credentials() -> tuple[str, str]:
    global _DUMMY_CREDENTIALS
    if _DUMMY_CREDENTIALS is None:
        _DUMMY_CREDENTIALS = hash_password(secrets.token_urlsafe(32))
    return _DUMMY_CREDENTIALS


def _client_ip(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"
    if peer in TRUSTED_PROXY_IPS:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",", 1)[0].strip() or peer
    return peer


def _prune_login_failures(now: float) -> None:
    for key, stamps in list(_LOGIN_FAILURES.items()):
        fresh = [t for t in stamps if now - t < LOGIN_WINDOW_SECONDS]
        if fresh:
            _LOGIN_FAILURES[key] = fresh
        else:
            del _LOGIN_FAILURES[key]


def _failure_keys(client_ip: str, email: str) -> tuple[tuple[str, str], tuple[str, str]]:
    return ("acct", email), ("ip", client_ip)


def _recent_failure_count(key: tuple[str, str], now: float) -> int:
    return len([t for t in _LOGIN_FAILURES.get(key, []) if now - t < LOGIN_WINDOW_SECONDS])


def _record_login_failure(keys: tuple[tuple[str, str], tuple[str, str]], now: float) -> None:
    _prune_login_failures(now)
    for key in keys:
        _LOGIN_FAILURES.setdefault(key, []).append(now)
    if len(_LOGIN_FAILURES) > MAX_TRACKED_LOGIN_KEYS:
        ordered = sorted(
            _LOGIN_FAILURES.items(),
            key=lambda item: max(item[1]) if item[1] else 0.0,
        )
        for key, _ in ordered[: len(_LOGIN_FAILURES) - MAX_TRACKED_LOGIN_KEYS]:
            _LOGIN_FAILURES.pop(key, None)


def _clear_login_failures(key: tuple[str, str]) -> None:
    _LOGIN_FAILURES.pop(key, None)


@router.post("/login")
def login(body: LoginInput, request: Request, response: Response):
    email = str(body.email).strip().lower()
    now = _now()
    acct_key, ip_key = _failure_keys(_client_ip(request), email)
    if (
        _recent_failure_count(acct_key, now) >= MAX_FAILURES
        or _recent_failure_count(ip_key, now) >= MAX_IP_LOGIN_FAILURES
    ):
        raise HTTPException(status_code=429, detail="Too many attempts. Try again in 5 minutes.")

    with db.get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,),
        ).fetchone()

    password_ok = False
    if row is not None and row["active"]:
        password_ok = verify_password(
            body.password,
            row["password_salt"],
            row["password_hash"],
        )
    else:
        salt, digest = _dummy_credentials()
        verify_password(body.password, salt, digest)

    if row is None or not row["active"] or not password_ok:
        _record_login_failure((acct_key, ip_key), now)
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
        )

    _clear_login_failures(acct_key)
    create_session(row["id"], response)

    return {"user": public_user(row)}


@router.get("/me")
def me(request: Request):
    return {"user": get_current_user(request)}


@router.post("/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get(SESSION_COOKIE)

    if token:
        with db.get_conn() as conn:
            conn.execute(
                "DELETE FROM sessions WHERE token_hash = ?",
                (token_hash(token),),
            )

    response.delete_cookie(
        key=SESSION_COOKIE,
        path="/",
        httponly=True,
        secure=os.getenv("COATGUARD_COOKIE_SECURE", "false").lower() == "true",
        samesite="lax",
    )

    return {"message": "Logged out successfully."}