"""Authentication/password-reset checks against a temporary database.

Run from the project folder:  python tests/test_auth.py
No server, real database, or existing user records are touched.
"""
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["COATGUARD_DB"] = str(Path(tempfile.mkdtemp()) / "test.db")

from fastapi import HTTPException  # noqa: E402

from backend import auth, database as db  # noqa: E402

results = []


def check(name, condition, extra=""):
    results.append(bool(condition))
    print(("PASS  " if condition else "FAIL  ") + name + (f"  -> {extra}" if not condition else ""))


class FakeRequest:
    def __init__(self, token=None, ip="127.0.0.1", headers=None):
        self.cookies = {auth.SESSION_COOKIE: token} if token else {}
        self.client = SimpleNamespace(host=ip)
        self.headers = headers or {}


class FakeResponse:
    def __init__(self):
        self.cookie = None

    def set_cookie(self, key, value, **kwargs):
        self.cookie = value


def add_user(email, password, role):
    salt, digest = auth.hash_password(password)
    with db.get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO users (email, display_name, password_salt, password_hash, role, active, created_at) "
            "VALUES (?, ?, ?, ?, ?, 1, ?)",
            (email, email.split("@")[0], salt, digest, role, datetime.now(timezone.utc).isoformat()),
        )
    return cur.lastrowid


def login_request(user_id):
    response = FakeResponse()
    auth.create_session(user_id, response)
    return FakeRequest(response.cookie)


def status_of(fn):
    try:
        fn()
    except HTTPException as error:
        return error.status_code
    return None


auth.init_auth_db()
admin_id = add_user("admin@example.com", "admin-password-123", "admin")
inspector_id = add_user("inspector@example.com", "inspector-password-123", "inspector")
other_id = add_user("other@example.com", "other-password-123", "inspector")

admin_req = login_request(admin_id)
inspector_req = login_request(inspector_id)
other_req = login_request(other_id)
anon_req = FakeRequest()

check("admin session is valid", auth.get_current_user(admin_req)["role"] == "admin")
check("inspector session is valid before reset", auth.get_current_user(inspector_req)["email"] == "inspector@example.com")

check("anonymous reset is rejected", status_of(lambda: auth.reset_password(auth.ResetPasswordInput(email="inspector@example.com", new_password="brand-new-password-123"), anon_req)) == 401)
check("inspector cannot reset passwords", status_of(lambda: auth.reset_password(auth.ResetPasswordInput(email="admin@example.com", new_password="brand-new-password-123"), other_req)) == 403)
check("reset missing user returns 404", status_of(lambda: auth.reset_password(auth.ResetPasswordInput(email="missing@example.com", new_password="brand-new-password-123"), admin_req)) == 404)

with db.get_conn() as conn:
    before = conn.execute("SELECT password_salt, password_hash FROM users WHERE id = ?", (inspector_id,)).fetchone()
check("old password verifies before reset", auth.verify_password("inspector-password-123", before["password_salt"], before["password_hash"]))

response = auth.reset_password(auth.ResetPasswordInput(email="inspector@example.com", new_password="brand-new-password-123"), admin_req)
check("admin reset succeeds", response["message"] == "Password reset successfully.")
check("reset invalidates target sessions", status_of(lambda: auth.get_current_user(inspector_req)) == 401)
check("admin session survives target reset", auth.get_current_user(admin_req)["role"] == "admin")

with db.get_conn() as conn:
    after = conn.execute("SELECT password_salt, password_hash FROM users WHERE id = ?", (inspector_id,)).fetchone()
check("old password no longer verifies", not auth.verify_password("inspector-password-123", after["password_salt"], after["password_hash"]))
check("new password verifies", auth.verify_password("brand-new-password-123", after["password_salt"], after["password_hash"]))

def try_login(email, password, ip="127.0.0.1", headers=None):
    request = FakeRequest(ip=ip, headers=headers)
    response = FakeResponse()
    try:
        result = auth.login(auth.LoginInput(email=email, password=password), request, response)
        return 200, result, response
    except HTTPException as error:
        return error.status_code, {"detail": error.detail}, response


# --- CGA-011: login timing parity and bounded rate limiting -----------------
orig = {
    "now": auth._now,
    "verify": auth.verify_password,
    "dummy": auth._DUMMY_CREDENTIALS,
    "max_failures": auth.MAX_FAILURES,
    "window": auth.LOGIN_WINDOW_SECONDS,
    "max_ip": auth.MAX_IP_LOGIN_FAILURES,
    "max_keys": auth.MAX_TRACKED_LOGIN_KEYS,
    "trusted": set(auth.TRUSTED_PROXY_IPS),
}
auth._LOGIN_FAILURES.clear()
add_user("ratelimit@example.com", "rate-password-123", "inspector")
try:
    good = try_login("admin@example.com", "admin-password-123")
    check("CGA011 correct login succeeds", good[0] == 200 and good[1]["user"]["email"] == "admin@example.com" and good[2].cookie)
    bad = try_login("admin@example.com", "wrong-password")
    check("CGA011 incorrect password fails", bad[0] == 401 and bad[1]["detail"] == "Invalid email or password.")

    captured = []
    auth._DUMMY_CREDENTIALS = ("dummy-salt", "dummy-hash")
    auth.verify_password = lambda password, salt, digest: captured.append((password, salt, digest)) or False
    missing = try_login("missing-cga011@example.com", "whatever-password")
    check("CGA011 unknown email uses dummy verify", missing[0] == 401 and captured and captured[-1][1:] == ("dummy-salt", "dummy-hash"))
    captured.clear()
    inactive_id = add_user("inactive-cga011@example.com", "inactive-password-123", "inspector")
    with db.get_conn() as conn:
        conn.execute("UPDATE users SET active = 0 WHERE id = ?", (inactive_id,))
    inactive = try_login("inactive-cga011@example.com", "inactive-password-123")
    check("CGA011 inactive account uses dummy verify", inactive[0] == 401 and captured and captured[-1][1:] == ("dummy-salt", "dummy-hash"))
    check("CGA011 unknown/inactive same generic response", missing[1]["detail"] == "Invalid email or password." and inactive[1]["detail"] == "Invalid email or password.")

    auth._LOGIN_FAILURES.clear()
    clock = {"t": 1000.0}
    auth._now = lambda: clock["t"]
    auth.verify_password = lambda *args: False
    auth.MAX_FAILURES = 2
    auth.MAX_IP_LOGIN_FAILURES = 100
    auth.MAX_TRACKED_LOGIN_KEYS = 1000
    r1 = try_login("ratelimit@example.com", "bad", "10.0.0.1")
    r2 = try_login("ratelimit@example.com", "bad", "10.0.0.1")
    r3 = try_login("ratelimit@example.com", "bad", "10.0.0.1")
    check("CGA011 account rate limit activates", r1[0] == 401 and r2[0] == 401 and r3[0] == 429 and r3[1]["detail"].startswith("Too many attempts"))
    clock["t"] += auth.LOGIN_WINDOW_SECONDS + 1
    auth.verify_password = lambda *args: True
    ok = try_login("ratelimit@example.com", "good", "10.0.0.1")
    check("CGA011 rate limit expiry allows later login", ok[0] == 200)

    auth._LOGIN_FAILURES.clear()
    clock["t"] = 2000.0
    auth.verify_password = lambda *args: False
    auth.MAX_FAILURES = 100
    auth.MAX_IP_LOGIN_FAILURES = 1
    auth.MAX_TRACKED_LOGIN_KEYS = 1000
    a = try_login("ip-user-a@example.com", "bad", "10.0.0.2")
    b = try_login("ip-user-b@example.com", "bad", "10.0.0.2")
    check("CGA011 IP limit applies across accounts", a[0] == 401 and b[0] == 429)
    c = try_login("ip-user-b@example.com", "bad", "10.0.0.3")
    check("CGA011 different IP has separate counter", c[0] == 401)

    auth._LOGIN_FAILURES.clear()
    auth.MAX_FAILURES = 1
    auth.MAX_IP_LOGIN_FAILURES = 100
    d = try_login("acct-a@example.com", "bad", "10.0.0.4")
    e = try_login("acct-a@example.com", "bad", "10.0.0.4")
    f = try_login("acct-b@example.com", "bad", "10.0.0.4")
    check("CGA011 account counters are separate", d[0] == 401 and e[0] == 429 and f[0] == 401)

    auth._LOGIN_FAILURES.clear()
    auth.MAX_IP_LOGIN_FAILURES = 1
    auth.MAX_FAILURES = 100
    clock["t"] = 3000.0
    untrusted1 = try_login("xff-a@example.com", "bad", "10.0.0.9", {"x-forwarded-for": "1.2.3.4"})
    untrusted2 = try_login("xff-b@example.com", "bad", "10.0.0.9", {"x-forwarded-for": "5.6.7.8"})
    check("CGA011 XFF ignored without trusted proxy", untrusted1[0] == 401 and untrusted2[0] == 429)
    auth.TRUSTED_PROXY_IPS = {"10.0.0.9"}
    auth._LOGIN_FAILURES.clear()
    trusted1 = try_login("xff-a@example.com", "bad", "10.0.0.9", {"x-forwarded-for": "1.2.3.4"})
    trusted2 = try_login("xff-b@example.com", "bad", "10.0.0.9", {"x-forwarded-for": "5.6.7.8"})
    check("CGA011 trusted proxy XFF is used", trusted1[0] == 401 and trusted2[0] == 401)
    auth.TRUSTED_PROXY_IPS = set()

    auth._LOGIN_FAILURES.clear()
    auth.MAX_FAILURES = 100
    auth.MAX_IP_LOGIN_FAILURES = 100
    auth.MAX_TRACKED_LOGIN_KEYS = 2
    for i in range(5):
        auth._record_login_failure((("acct", f"flood{i}@example.com"), ("ip", f"10.1.0.{i}")), clock["t"])
    check("CGA011 failure keys are bounded", len(auth._LOGIN_FAILURES) <= 2)
    auth.MAX_TRACKED_LOGIN_KEYS = 1000
    auth._LOGIN_FAILURES.clear()
    auth._record_login_failure((("acct", "expire@example.com"), ("ip", "10.2.0.1")), clock["t"])
    clock["t"] += auth.LOGIN_WINDOW_SECONDS + 1
    auth._prune_login_failures(clock["t"])
    check("CGA011 expired entries are pruned", len(auth._LOGIN_FAILURES) == 0)
finally:
    auth._now = orig["now"]
    auth.verify_password = orig["verify"]
    auth._DUMMY_CREDENTIALS = orig["dummy"]
    auth.MAX_FAILURES = orig["max_failures"]
    auth.LOGIN_WINDOW_SECONDS = orig["window"]
    auth.MAX_IP_LOGIN_FAILURES = orig["max_ip"]
    auth.MAX_TRACKED_LOGIN_KEYS = orig["max_keys"]
    auth.TRUSTED_PROXY_IPS = orig["trusted"]
    auth._LOGIN_FAILURES.clear()

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
