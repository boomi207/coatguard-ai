"""CGA-014 upload cleanup unit checks. Uses temporary DB/upload paths only."""
import os
import sys
import tempfile
from pathlib import Path

root = Path(tempfile.mkdtemp())
os.environ["COATGUARD_DB"] = str(root / "unit.db")
os.environ["COATGUARD_UPLOAD_DIR"] = str(root / "uploads")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import inspections as insp  # noqa: E402

results = []


def check(name, condition, extra=""):
    results.append(bool(condition))
    print(("PASS  " if condition else "FAIL  ") + name + (f"  -> {extra}" if not condition else ""))


upload_dir = Path(os.environ["COATGUARD_UPLOAD_DIR"])
upload_dir.mkdir(parents=True, exist_ok=True)
HEX = "0123456789abcdef" * 2

name1 = f"{HEX}.png"
path1 = upload_dir / name1
path1.write_bytes(b"orphan")
insp.register_upload(name1, 1)
insp._cleanup_orphaned_upload(name1, 1)
check("cleanup removes owned orphan", not path1.exists() and name1 not in insp._PENDING_UPLOADS)

name2 = f"{'abcdef0123456789' * 2}.png"
path2 = upload_dir / name2
path2.write_bytes(b"other user")
insp.register_upload(name2, 1)
insp._cleanup_orphaned_upload(name2, 2)
check("cleanup cannot delete another user's pending upload", path2.exists() and insp._PENDING_UPLOADS.get(name2) == 1)
insp._cleanup_orphaned_upload(name2, 1)
check("owner cleanup removes orphan", not path2.exists())

name3 = f"{'1111111122222222' * 2}.png"
path3 = upload_dir / name3
path3.write_bytes(b"in use")
insp.db.create_inspection(image_filename=name3, component_id="UNIT-IN-USE")
insp.register_upload(name3, 1)
insp._cleanup_orphaned_upload(name3, 1)
check("existing inspection image is protected", path3.exists())

name4 = f"{'3333333344444444' * 2}.png"
path4 = upload_dir / name4
path4.write_bytes(b"check fails")
insp.register_upload(name4, 1)
original = insp.db.image_has_inspection
insp.db.image_has_inspection = lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("db unavailable"))
try:
    insp._cleanup_orphaned_upload(name4, 1)
    cleanup_error = ""
except Exception as exc:  # cleanup must not raise
    cleanup_error = repr(exc)
finally:
    insp.db.image_has_inspection = original
check("cleanup failure does not raise or delete", cleanup_error == "" and path4.exists(), cleanup_error)

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
