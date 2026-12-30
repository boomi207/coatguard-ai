# CoatGuard AI — Complete Project Fix Report

This report summarizes the confirmed fixes implemented across Phase 6A–6E and the final CGA-009 database-integrity fix.

## Root causes fixed

- CGA-011: unknown/inactive login attempts skipped password verification; rate limiting was per-email only and unbounded.
- CGA-003: password reset existed only as API; no admin UI.
- CGA-010: `human_correction` was not tied to `decision == "Corrected"`.
- CGA-012: reviews were overwritten on the inspection row and attribution used display names only.
- CGA-014: upload and inspection creation were separate requests with no compensating cleanup.
- CGA-009: inspection IDs were derived from lexical `MAX(inspection_id)` per day, allowing reuse after deletion and failure at the 9,999 boundary.

## Files changed

- `backend/auth.py` — dummy-hash verification, bounded expiring account/IP rate limiting, trusted proxy handling.
- `tests/test_auth.py` — CGA-011 deterministic tests.
- `lib/password-reset.ts`, `components/settings-workspace.tsx`, `tests/frontend_password_reset.test.mjs` — admin password reset UI.
- `backend/database.py` — CGA-010 validation, `inspection_reviews` history, `inspection_counters`, atomic review/history insert, safe review listing.
- `backend/inspections.py` — authenticated reviewer id, metadata limits for cleanup, pending-upload cleanup, CGA-009 atomic ID allocation via DB counter.
- `backend/main.py` — authenticated upload registers pending ownership.
- `tests/test_database.py`, `tests/test_inspections_api.py`, `tests/test_review_history.py`, `tests/test_review_history_api.py`, `tests/test_upload_cleanup.py`, `tests/test_upload_cleanup_unit.py`, `tests/test_inspection_ids.py` — regression coverage.
- `PHASE6*_FIX_REPORT.md`, `PHASE6A_FINAL_VERIFICATION_REPORT.md` — phase reports.

## Exact implementation highlights

- `inspection_counters(day TEXT PRIMARY KEY, next_seq INTEGER NOT NULL)` added to schema.
- `init_db()` runs `SCHEMA`, `_backfill_inspection_counters()`, `_backfill_legacy_reviews()`.
- `_backfill_inspection_counters()` parses existing `INSP-YYYYMMDD-NNNN` IDs and upserts `next_seq = MAX(existing, observed)` so counters never move backward.
- `create_inspection()` now executes `BEGIN IMMEDIATE`, then:
  `INSERT INTO inspection_counters ... ON CONFLICT(day) DO UPDATE SET next_seq = next_seq + 1 RETURNING next_seq`
  and inserts the inspection in the same transaction. Allocation and insertion commit or roll back together.
- `save_review()` updates the inspection and inserts `inspection_reviews` in one transaction; `reviewer_user_id` comes only from the authenticated user.
- Upload cleanup deletes only `SAFE_NAME` files recorded as pending for the same user, only when `image_has_inspection()` is false, and never replaces the original API error.

## API behavior before/after

- Login: same generic failure response; unknown/inactive now perform comparable PBKDF2 work and are throttled by account+IP.
- Reviews: same request/response shape; invalid correction combinations now 400; history endpoint exposes immutable review records without secrets.
- Inspection IDs: same `INSP-YYYYMMDD-NNNN` format for normal volumes; sequence now comes from a durable counter, supports >9,999/day, and is not reused after delete.
- Upload/create: same endpoints; failed create now removes only safe orphaned uploads.

## Verification

See `COATGUARD_FINAL_TEST_REPORT.md` for exact commands/results. All executed checks passed on isolated temporary DB/upload paths.

## Remaining issues

- CGA-008 legacy non-UUID upload names remain unsupported pending a confirmed need/migration.
- Rate limiting and pending-upload ownership are process-local.
- Cookie `Secure`, CORS, docs, and production env defaults remain deployment configuration.
