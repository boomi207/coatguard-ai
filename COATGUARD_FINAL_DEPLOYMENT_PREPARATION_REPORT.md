# CoatGuard AI — Final Deployment Preparation Report

Status: **READY WITH MANUAL CONFIGURATION REQUIRED**
No deployment was performed. No application code was changed in this pass; only deployment documentation/configuration examples were added.

## Files inspected

- Reports: `COATGUARD_COMPLETE_PROJECT_AUDIT_REPORT.md`, `COATGUARD_COMPLETE_PROJECT_FIX_REPORT.md`, `COATGUARD_FINAL_TEST_REPORT.md`, `COATGUARD_DEPLOYMENT_READINESS_REPORT.md`, `COATGUARD_FINAL_INDEPENDENT_VERIFICATION_REPORT.md`.
- Backend: `backend/main.py`, `backend/auth.py`, `backend/database.py`, `backend/inspections.py`, `backend/highlight.py`, `backend/inference.py`, `requirements.txt`.
- Frontend: `lib/api.ts`, `lib/password-reset.ts`, `components/settings-workspace.tsx`, `components/auth-gate.tsx`, `vite.config.mjs`, `package.json`, `tsconfig.json`.
- Tests: `tests/test_*.py`, `tests/*.test.mjs`.

## Files changed

Added only:

- `.env.example` — runtime variables actually read by the app; no fake session secret.
- `DEPLOYMENT_GUIDE.md`
- `PRODUCTION_ENVIRONMENT_CHECKLIST.md`
- `DATABASE_BACKUP_AND_RESTORE.md`
- `DEPLOYMENT_SECURITY_CHECKLIST.md`
- `DEPLOYMENT_LIMITATIONS.md`
- `COATGUARD_FINAL_DEPLOYMENT_PREPARATION_REPORT.md`

No backend/frontend source files were modified. Nothing was staged, committed, or pushed.

## Configuration completed

Verified actual supported variables from source:

- Backend: `COATGUARD_DB`, `COATGUARD_UPLOAD_DIR`, `COATGUARD_COOKIE_SECURE`, `COATGUARD_MAX_LOGIN_FAILURES`, `COATGUARD_LOGIN_WINDOW_SECONDS`, `COATGUARD_MAX_IP_LOGIN_FAILURES`, `COATGUARD_MAX_TRACKED_LOGIN_KEYS`, `COATGUARD_TRUSTED_PROXY_IPS`.
- Vite dev/preview proxy only: `COATGUARD_API_URL`.
- No `COATGUARD_SESSION_SECRET` exists; sessions use `secrets.token_urlsafe(32)` stored as SHA-256 hashes.

Frontend API base is fixed to same-origin `/api/backend` (`lib/api.ts`). Production must proxy `/api/backend/*` to FastAPI and strip the prefix; `vite.config.mjs` already does this for dev/preview only.

## Security checks

- HTTPS required for production; set `COATGUARD_COOKIE_SECURE=true`.
- Keep backend private behind reverse proxy; expose only `/api/backend/*`.
- Restrict/disable FastAPI `/docs` and `/openapi.json` if not needed.
- Keep CORS default/same-origin; no wildcard CORS added.
- Upload validation, auth, admin/inspector authorization, review history, ID reliability, and orphan cleanup remain as previously verified.
- Rate limiting and pending-upload ownership are process-local; use `--workers 1`.

## Tests executed and exact results

Backend unit/integration:

- `tests/test_inspection_ids.py`: **11/11 passed**
- `tests/test_review_history.py`: **17/17 passed**
- `tests/test_upload_cleanup_unit.py`: **5/5 passed**
- `tests/test_database.py`: **29/29 passed**
- `tests/test_auth.py`: **25/25 passed**
- `python -m compileall backend tests`: **passed**

Isolated API server `127.0.0.1:8031`, temp `COATGUARD_DB=/tmp/coatguard-deploy.Gm1CcV/db/app.db`, `COATGUARD_UPLOAD_DIR=/tmp/coatguard-deploy.Gm1CcV/uploads`:

- `tests/test_api.py`: **19/19 passed**
- `tests/test_inspections_api.py`: **22/22 passed**
- `tests/test_ai_api.py`: **11/11 passed**
- `tests/test_review_history_api.py`: **17/17 passed**
- `tests/test_upload_cleanup.py`: **11/11 passed**

Frontend:

- `node tests/frontend_upload_401.test.mjs`: **passed**
- `node tests/frontend_password_reset.test.mjs`: **passed**
- `npx.cmd tsc --noEmit --incremental false`: **passed**
- `npm.cmd run build`: **passed** — 2184 modules transformed, `dist/` produced

All write tests used temporary DB/upload paths; real DB/uploads were not accessed.

## Deployment instructions summary

1. Set persistent `COATGUARD_DB` and `COATGUARD_UPLOAD_DIR`.
2. Set `COATGUARD_COOKIE_SECURE=true` for HTTPS and configure trusted proxy IPs only if behind a proxy.
3. Run backend from repo root: `.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1`.
4. Run `npm.cmd run build` and serve `dist/` statically.
5. Configure reverse proxy: `/api/backend/*` → `http://127.0.0.1:8000/*` with prefix stripped.
6. Enforce HTTPS, restrict docs if needed, and verify `/api/backend/health`.

## Hosting recommendation

Use a single VM/container or small VPS with:

- persistent volume for `COATGUARD_DB` and `COATGUARD_UPLOAD_DIR`,
- one Uvicorn worker,
- nginx/Caddy as TLS-terminating reverse proxy,
- static hosting for `dist/` on the same origin.

Avoid serverless/ephemeral storage for SQLite/uploads. A PaaS is acceptable only if it provides persistent volumes and a stable private backend address; static frontend hosting alone cannot run FastAPI.

## Remaining limitations

See `DEPLOYMENT_LIMITATIONS.md`: SQLite single-writer, process-local rate limits/upload ownership, secure-cookie/docs/CORS env configuration, heuristic AI limitations, CGA-008 legacy upload names, and operational backup/licensing tasks.

## Manual actions still required

- Choose hosting platform and provision persistent storage.
- Set production env vars and secrets-free configuration.
- Configure HTTPS and reverse proxy mapping.
- Create/verify first admin account through the normal signup flow.
- Test backup/restore on the target storage.
- Restrict API docs if required by policy.

## Final status

**READY WITH MANUAL CONFIGURATION REQUIRED**
