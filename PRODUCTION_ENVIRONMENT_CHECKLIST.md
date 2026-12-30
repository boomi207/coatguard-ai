# CoatGuard AI Production Environment Checklist

Complete before exposing the app beyond a controlled internal network.

## Backend

- [ ] Python 3.10+ virtual environment created.
- [ ] `pip install -r requirements.txt` completed.
- [ ] `COATGUARD_DB` set to a persistent absolute path.
- [ ] `COATGUARD_UPLOAD_DIR` set to a persistent absolute path.
- [ ] Both paths are writable by the service account and backed up.
- [ ] `COATGUARD_COOKIE_SECURE=true` when serving HTTPS.
- [ ] `COATGUARD_TRUSTED_PROXY_IPS` set only to actual proxy IPs; empty for direct exposure.
- [ ] Login rate-limit env vars reviewed; defaults are acceptable for controlled use.
- [ ] Uvicorn started from repo root: `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1`.
- [ ] `/api/backend/health` returns healthy through the proxy.

## Frontend

- [ ] `npm install` completed.
- [ ] `npm run build` completed successfully.
- [ ] `dist/` is served as static files.
- [ ] No `npm run dev` or Vite preview in production.
- [ ] Reverse proxy maps `/api/backend/*` to FastAPI and strips the prefix.
- [ ] Cookies are same-origin; no cross-origin credentials are required.
- [ ] HTTPS is terminated at the proxy/load balancer.

## Security

- [ ] HTTPS enforced; HTTP redirects to HTTPS.
- [ ] FastAPI `/docs` and `/openapi.json` are restricted at the proxy or disabled if not needed.
- [ ] CORS remains default/same-origin; do not add wildcard CORS.
- [ ] Upload directory is not publicly listable outside authenticated API routes.
- [ ] No secrets are committed; `.env` is not deployed to the repo.
- [ ] Logs do not contain passwords, session tokens, or full filesystem paths for routine errors.

## Data

- [ ] SQLite backup procedure tested.
- [ ] Restore procedure tested on a copy.
- [ ] Upload files are included in backup scope.
- [ ] Inspection IDs and review history are preserved; do not reset the DB.

## Verification

- [ ] Backend health endpoint OK.
- [ ] Login works for admin and inspector.
- [ ] Upload → inspection → review → history works through the proxy.
- [ ] 401 handling returns users to login.
- [ ] Production frontend build was produced after the final code change.
