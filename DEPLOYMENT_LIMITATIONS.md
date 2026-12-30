# CoatGuard AI Deployment Limitations

## Platform limits

- SQLite is single-writer. Use one Uvicorn worker for the safest deployment; higher concurrency requires a different database architecture.
- Login rate limiting and pending-upload ownership are process-local. Multi-worker/multi-host deployments do not share these counters.
- Uploaded images and the SQLite DB must live on persistent storage; serverless/ephemeral filesystems are unsuitable.

## Security limits

- Cookie `Secure` defaults to false; it must be enabled for HTTPS.
- FastAPI docs/OpenAPI remain enabled by default unless restricted at the proxy or app config.
- No wildcard CORS is configured; the app expects same-origin `/api/backend` proxying.
- Rate limiting is best-effort process-local, not a distributed WAF/rate-limit service.

## Functional limits

- The AI/highlight feature is heuristic candidate detection, not a trained validated model; do not claim accuracy.
- Dark-on-black and pale-on-white low-contrast defects are documented weak spots.
- CGA-008: legacy non-UUID filenames in `uploads/` are not migrated; only server-generated UUID names are served/deleted.
- Inspection IDs are per-day counters and never reused after deletion; review history remains tied to immutable IDs.

## Operational limits

- Backup/restore, secret rotation, monitoring, and dataset licensing/provenance remain manual operational tasks.
- No deployment has been performed by this preparation; all claims are code/test/documentation verified only.
