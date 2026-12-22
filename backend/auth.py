
"""Secure authentication API for CoatGuard AI."""

import hashlib
import hmac
import os
import secrets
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


@router.post("/login")
def login(body: LoginInput, response: Response):
    email = str(body.email).strip().lower()

    with db.get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,),
        ).fetchone()

    if (
        row is None
        or not row["active"]
        or not verify_password(
            body.password,
            row["password_salt"],
            row["password_hash"],
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
        )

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
