# CoatGuard AI Deployment Security Checklist

This is an operational checklist, not a security certification.

## Transport and cookies

- Serve the app only over HTTPS in production.
- Set `COATGUARD_COOKIE_SECURE=true` for HTTPS deployments.
- Keep `SameSite=Lax` and `HttpOnly` cookie behavior unchanged.
- Do not expose the backend directly to the public internet; keep it behind the reverse proxy on localhost/private network.

## Authentication and authorization

- First registered user becomes admin; signup closes afterward.
- Inspectors cannot access admin endpoints such as `/auth/inspectors` or `/auth/reset-password`.
- Passwords are PBKDF2-SHA256 hashed; never log or return password fields.
- Session tokens are random and stored as SHA-256 hashes; do not add a fake session-secret env var.

## Rate limiting and abuse

- Login failures are throttled by account and trusted client IP.
- Counters are process-local; with `--workers 1` they are consistent for a single process.
- Set `COATGUARD_TRUSTED_PROXY_IPS` only to real proxy IPs; otherwise X-Forwarded-For is ignored.
- Uploads are limited to JPG/PNG, 10 MB, real image content, and server-generated UUID filenames.

## API surface

- Restrict or disable FastAPI `/docs` and `/openapi.json` in production if not needed.
- Keep CORS default/same-origin; do not add wildcard CORS.
- Ensure `/api/backend/*` is the only public API path and maps to authenticated FastAPI routes.

## Files and data

- Upload cleanup deletes only safe UUID filenames owned by the pending user and never deletes inspection-referenced images.
- Do not make `uploads/` or `data/` publicly downloadable.
- Keep backups encrypted and access-controlled.

## Logging

- Routine error logs may include safe filenames but should not include passwords, session tokens, or secrets.
- Review reverse-proxy and application logs for credential leakage before production.
