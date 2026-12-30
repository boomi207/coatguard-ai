# CoatGuard AI — Deployment Readiness Report

## Status

**READY WITH DOCUMENTED LIMITATIONS**

The audited code paths are functional, tested, and internally consistent for a controlled/internal HTTPS deployment. Public internet exposure should wait until the environment hardening items below are explicitly configured and verified.

## Verified deployment surface

- FastAPI backend with `/health`, auth, upload, inspections, review history, AI status/analyze/overlay endpoints.
- React + Vite frontend with production build (`npm run build` passed).
- SQLite schema auto-initializes via `backend/inspections.py` → `db.init_db()`; migrations are additive and repeatable.
- Upload directory configurable by `COATGUARD_UPLOAD_DIR`; database by `COATGUARD_DB`.
- Auth uses PBKDF2 password hashing, HttpOnly session cookies, admin/inspector roles, server-side authorization.
- Inspection IDs use durable per-day counters; review history is immutable and transactionally linked.
- Upload cleanup removes only safe orphaned files and never deletes inspection-referenced images.

## Required environment configuration

Set before production:

- `COATGUARD_DB` — persistent SQLite path outside the web root.
- `COATGUARD_UPLOAD_DIR` — persistent upload directory outside the web root.
- `COATGUARD_SESSION_SECRET` or equivalent auth secret if the deployment expects a stable secret; verify current auth implementation env names before relying on defaults.
- `COATGUARD_COOKIE_SECURE=1` (or the actual env name used by `backend/auth.py`) for HTTPS deployments.
- Trusted proxy IPs only if behind a reverse proxy; otherwise leave X-Forwarded-For untrusted.
- Rate-limit thresholds only if defaults are insufficient; they are process-local.

## Startup commands

Backend (from repo root):

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Frontend build/serve:

```powershell
npm.cmd run build
# serve dist/ with the chosen static host or proxy /api to FastAPI
```

## Known limitations / pre-deployment checklist

1. Cookie `Secure` defaults to false; set the secure-cookie env for HTTPS.
2. CORS and FastAPI docs remain framework defaults; restrict docs and CORS at the reverse proxy or app config for public exposure.
3. Login rate limiting and pending-upload ownership are process-local; multi-worker/multi-host deployments need a shared store or accept per-process limits.
4. SQLite is single-writer; sufficient for controlled internal use, not high-concurrency public scale.
5. CGA-008: legacy non-UUID filenames in `uploads/` are not migrated; only server-generated UUID names are served/deleted.
6. AI highlighting is heuristic candidate detection, not a trained/validated defect model; do not claim accuracy.
7. Dark-on-black and pale-on-white low-contrast defects are documented weak spots.
8. Backup/restore, audit retention, secret rotation, and dataset licensing/provenance remain operational/legal tasks.
9. No deployment was performed; no real DB/uploads were touched.

## Evidence

See `COATGUARD_FINAL_TEST_REPORT.md` for all executed commands and exact pass counts.
