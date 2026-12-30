"""Signed-in HTTP client shared by the API tests."""
import os
import sys

import requests

BASE = os.environ.get("COATGUARD_API_BASE", "http://127.0.0.1:8000")
client = requests.Session()

account = {
    "email": os.environ.get("COATGUARD_TEST_EMAIL", "tester@example.com"),
    "password": os.environ.get("COATGUARD_TEST_PASSWORD", ""),
}
if len(account["password"]) < 12:
    sys.exit("Set COATGUARD_TEST_PASSWORD (12+ characters) first.")

if client.get(f"{BASE}/auth/status").json()["needs_setup"]:
    client.post(f"{BASE}/auth/signup", json={**account, "display_name": "Tester"}).raise_for_status()
else:
    client.post(f"{BASE}/auth/login", json=account).raise_for_status()
