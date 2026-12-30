"""Automatic API test. Run while the backend is running:  python tests/test_api.py"""
import io
import os
import sys

from _auth import client as requests
from PIL import Image

BASE = os.environ.get("COATGUARD_API_BASE", "http://127.0.0.1:8000")
results = []


def check(name, condition, extra=""):
    results.append(condition)
    print(("PASS  " if condition else "FAIL  ") + name + (f"  -> {extra}" if not condition else ""))


def make_image(fmt="PNG", size=(64, 48)):
    buf = io.BytesIO()
    Image.new("RGB", size, (30, 60, 160)).save(buf, fmt)
    return buf.getvalue()


def corrupt_png():
    data = bytearray(make_image("PNG"))
    pos = data.find(b"IDAT")
    if pos != -1:
        data[pos + 12] ^= 0xFF
    return bytes(data)


r = requests.get(f"{BASE}/health"); check("GET /health", r.status_code == 200 and r.json()["status"] == "healthy")
r = requests.get(f"{BASE}/"); check("GET /", r.status_code == 200)

r = requests.post(f"{BASE}/upload", files={"file": ("part.png", make_image("PNG"), "image/png")})
check("upload valid PNG", r.status_code == 200, r.text)
name = r.json().get("filename", "") if r.ok else ""
check("upload returns width/height", r.ok and r.json().get("width") == 64 and r.json().get("height") == 48)

r = requests.post(f"{BASE}/upload", files={"file": ("photo.png", make_image("JPEG"), "image/png")})
check("JPEG named .png is saved as .jpg", r.ok and r.json()["filename"].endswith(".jpg"), r.text)
name2 = r.json().get("filename", "") if r.ok else ""

r = requests.post(f"{BASE}/upload", files={"file": ("notes.txt", b"hello", "text/plain")})
check("reject .txt", r.status_code == 400)
r = requests.post(f"{BASE}/upload", files={"file": ("fake.png", b"this is not an image", "image/png")})
check("reject fake .png (not a real image)", r.status_code == 400, r.text)
r = requests.post(f"{BASE}/upload", files={"file": ("corrupt.png", corrupt_png(), "image/png")})
check("reject corrupt PNG", r.status_code == 400 and "not a valid image" in r.text.lower(), r.text[:160])
r = requests.post(f"{BASE}/upload", files={"file": ("empty.png", b"", "image/png")})
check("reject empty file", r.status_code == 400)
r = requests.post(f"{BASE}/upload", files={"file": ("big.png", b"0" * (10 * 1024 * 1024 + 5), "image/png")})
check("reject file over 10 MB", r.status_code == 413, r.text[:100])
r = requests.post(f"{BASE}/upload", files={"file": ("x.gif", make_image("GIF"), "image/gif")})
check("reject .gif", r.status_code == 400)

r = requests.get(f"{BASE}/uploads"); check("list contains uploaded file", r.ok and name in r.json()["files"])
r = requests.get(f"{BASE}/uploads/{name}/info"); check("info", r.ok and r.json()["width"] == 64, r.text)
r = requests.get(f"{BASE}/uploads/{name}"); check("view image", r.ok and r.headers["content-type"].startswith("image/"))
r = requests.get(f"{BASE}/uploads/nothere.png"); check("view missing -> 404", r.status_code == 404)
r = requests.get(f"{BASE}/uploads/..%2Fmain.py"); check("path traversal blocked", r.status_code in (404, 422))
for n in (name, name2):
    r = requests.delete(f"{BASE}/uploads/{n}"); check(f"delete {n[:8]}", r.ok, r.text)
r = requests.get(f"{BASE}/uploads/{name}"); check("deleted image -> 404", r.status_code == 404)

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
