# CoatGuard AI — Complete Project Audit Report

Date: 2026-12-30
Scope: full repository audit after Phase 6 fixes, with focus on backend security, database integrity, review history, upload cleanup, frontend contract, AI/OpenCV behavior, and deployment readiness.

## Files inspected

Backend: `backend/main.py`, `backend/auth.py`, `backend/database.py`, `backend/inspections.py`, `backend/highlight.py`, `backend/inference.py`, `backend/requirements.txt`.
Frontend: `App.tsx`, `components/auth-gate.tsx`, `components/login-screen.tsx`, `components/analytics-workspace.tsx`, `components/dashboard-overview.tsx`, `components/inspection-workspace.tsx`, `components/inspection-list-workspace.tsx`, `components/settings-workspace.tsx`, `components/upload-workspace.tsx`, `components/inspectors-workspace.tsx`, `lib/api.ts`, `lib/auth.ts`, `lib/highlight.ts`, `lib/password-reset.ts`, `types/index.ts`.
Tests/config: `tests/*.py`, `tests/*.mjs`, `package.json`, `vite.config.ts`, `tsconfig.json`, `README.md`, prior `PHASE*` reports.

## Confirmed issue status

| ID | Status | Evidence / notes |
|---|---|---|
| CGA-003 | FIXED | Admin-only password reset UI added in `components/settings-workspace.tsx` using existing `GET /auth/inspectors` and `POST /auth/reset-password`; helper `lib/password-reset.ts`; tests `tests/frontend_password_reset.test.mjs`. |
| CGA-008 | REMAINING LOW | `backend/main.py` `SAFE_NAME` only accepts server-generated UUID filenames; no legacy-name migration was added because no confirmed legacy files exist in the repo and real `uploads/` was not accessed. Documented limitation. |
| CGA-009 | FIXED | `inspection_counters` table now allocates per-day sequence atomically; `create_inspection()` uses UPSERT/RETURNING inside the same transaction as the insert; backfill seeds counters from existing IDs without lowering them; IDs are not reused after delete and support >9,999/day. Tests `tests/test_inspection_ids.py` 11/11. |
| CGA-010 | FIXED | `human_correction` is accepted only when `decision == "Corrected"`; invalid combinations return 400 before DB mutation. Verified in `test_database.py`/`test_inspections_api.py`. |
| CGA-011 | FIXED | Unknown/inactive users run dummy PBKDF2 verification; bounded expiring account+IP counters; trusted-proxy-aware client IP; configurable thresholds. Process-local limitation documented. |
| CGA-012 | FIXED | `inspection_reviews` history table records authenticated `reviewer_user_id`, server timestamp, decision/correction/notes; legacy rows marked `legacy=1` with NULL user id; `save_review()` writes inspection update + history atomically. IDs are now stable/non-reused by CGA-009, preventing history association errors. |
| CGA-014 | FIXED | Upload registers pending ownership for the authenticated user; failed inspection creation cleans only safe unreferenced owned orphans; existing inspection images are protected; cleanup errors are logged without paths. |
| CGA-001/002/015 | PARTIAL / HYGIENE | Legacy Streamlit/frontend/dependency/docs cleanup remains low priority; not required for runtime correctness and not changed in this phase. |

## Security audit result

Verified: authenticated routes, admin/inspector role checks, PBKDF2 password hashing, HttpOnly session cookies, upload content validation and path safety, parameterized SQL, no frontend token storage/XSS sinks, global 401 handling, admin-only user/reset endpoints.

Still configured by environment, not changed in this phase: cookie `Secure` defaults to false, CORS/docs remain FastAPI defaults, rate limiting is process-local. These are deployment configuration items, not code defects introduced by the fixes.

## AI/OpenCV audit result

Implemented and tested: upload validation, candidate-region highlighting with honest "AI candidate, not a trained model" labeling, no fabricated predictions when no model is available, review preservation across re-analysis, overlay PNG generation.

Limitations: dark-on-black and pale-on-white low-contrast defects are not reliably detected; bolt-hole suppression is heuristic; model accuracy is not claimed; dataset licensing/provenance remains a deployment/legal checklist item.

## Readiness conclusion

No critical confirmed defect remains in the audited scope. The project is suitable for controlled/internal HTTPS deployment with explicit environment configuration. Public production exposure still requires the documented deployment hardening items.
