"""CGA-014 upload cleanup API tests. Requires isolated backend, COATGUARD_TEST_DB and COATGUARD_TEST_UPLOAD_DIR."""
import io
import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _auth import client as requests  # noqa: E402
from PIL import Image  # noqa: E402

BASE = os.environ.get("COATGUARD_API_BASE", "http://127.0.0.1:8000")
TEST_DB = os.environ.get("COATGUARD_TEST_DB")
TEST_UPLOADS = os.environ.get("COATGUARD_TEST_UPLOAD_DIR")
if not TEST_DB or not TEST_UPLOADS:
    sys.exit("Set COATGUARD_TEST_DB and COATGUARD_TEST_UPLOAD_DIR to isolated paths.")
results = []


def check(name, condition, extra=""):
    results.append(bool(condition))
    print(("PASS  " if condition else "FAIL  ") + name + (f"  -> {extra}" if not condition else ""))


def upload(color=(10, 20, 30)):
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), color).save(buf, "PNG")
    r = requests.post(f"{BASE}/upload", files={"file": ("cleanup.png", buf.getvalue(), "image/png")})
    return r


def filenames():
    r = requests.get(f"{BASE}/uploads")
    return set(r.json().get("files", []))


before = filenames()
up = upload()
check("upload succeeds", up.status_code == 200, up.text)
filename = up.json().get("filename", "")
created = requests.post(f"{BASE}/inspections", json={"image_filename": filename, "component_id": "CGA014-OK", "component_name": "keep me", "original_filename": "cleanup.png"})
check("inspection creation succeeds", created.status_code == 201, created.text)
iid = created.json().get("inspection_id", "")
check("successful inspection keeps image", filename in filenames() and requests.get(f"{BASE}/inspections/{iid}").json().get("image_filename") == filename)

bad = requests.post(f"{BASE}/upload", files={"file": ("bad.txt", b"not image", "text/plain")})
check("invalid upload rejected", bad.status_code == 400, bad.text)
check("invalid upload creates no file", filenames() == before | {filename})

# Force the inspections INSERT to fail, then verify the orphan is removed.
conn = sqlite3.connect(TEST_DB)
conn.execute("DROP TRIGGER IF EXISTS cga014_fail_insert")
conn.execute("CREATE TRIGGER cga014_fail_insert BEFORE INSERT ON inspections BEGIN SELECT RAISE(ABORT, 'forced insert failure'); END")
conn.commit()
conn.close()
try:
    orphan_upload = upload((40, 50, 60))
    orphan = orphan_upload.json().get("filename", "")
    failed = requests.post(f"{BASE}/inspections", json={"image_filename": orphan, "component_id": "CGA014-FAIL"})
    check("db failure returns server error", failed.status_code >= 500, failed.text)
    check("failed inspection cleans orphan", orphan not in filenames(), orphan)
finally:
    conn = sqlite3.connect(TEST_DB)
    conn.execute("DROP TRIGGER IF EXISTS cga014_fail_insert")
    conn.commit()
    conn.close()

validation_upload = upload((70, 80, 90))
validation_name = validation_upload.json().get("filename", "")
long_meta = requests.post(f"{BASE}/inspections", json={"image_filename": validation_name, "component_id": "x" * 61})
check("long metadata rejected", long_meta.status_code == 400, long_meta.text)
check("validation failure cleans orphan", validation_name not in filenames(), validation_name)

# A failed create for an image already used by an inspection must not delete it.
reuse = requests.post(f"{BASE}/inspections", json={"image_filename": filename, "component_id": "x" * 61})
check("in-use image failure rejected", reuse.status_code == 400, reuse.text)
check("existing inspection image remains", filename in filenames() and requests.get(f"{BASE}/inspections/{iid}").status_code == 200)

requests.delete(f"{BASE}/inspections/{iid}")
requests.delete(f"{BASE}/uploads/{filename}")

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
