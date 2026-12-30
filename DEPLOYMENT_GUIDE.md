# CoatGuard AI Deployment Guide

## Architecture

- Frontend: React + Vite, built to static files in `dist/`.
- Backend: FastAPI served by Uvicorn as `backend.main:app`.
- Data: SQLite database plus uploaded images on persistent storage.
- API path: the frontend calls same-origin `/api/backend/*`; the web server/reverse proxy must strip `/api/backend` and forward to FastAPI.

## Windows local setup

```powershell
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install -r requirements.txt
npm install
copy .env.example .env
```

Backend terminal:

```powershell
$env:COATGUARD_DB = "C:\path\to\persistent\coatguard.db"
$env:COATGUARD_UPLOAD_DIR = "C:\path\to\persistent\uploads"
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Frontend terminal:

```powershell
npm.cmd run dev
```

Open http://localhost:5173. The Vite dev/preview server proxies `/api/backend` to `COATGUARD_API_URL` (default `http://127.0.0.1:8000`).

## Production build

```powershell
npm.cmd run build
```

Serve `dist/` as static files. Do not run `npm run dev` in production.

## Backend production startup

Run from the repository root so `backend.` imports resolve:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Use `--workers 1` unless you have replaced process-local rate limiting and pending-upload ownership with shared storage. SQLite is single-writer; one worker is the safest default.

## Required reverse-proxy mapping

The frontend uses `API = "/api/backend"`. Map:

```text
/api/backend/*  ->  http://127.0.0.1:8000/*
```

Example intent for nginx/Caddy: strip the `/api/backend` prefix and proxy the remainder to FastAPI. Also proxy or serve `/uploads` only through the API path already used by the frontend; do not expose the upload directory as a public static root.

## Persistence requirements

- `COATGUARD_DB` must point to persistent storage, not temp/cache.
- `COATGUARD_UPLOAD_DIR` must point to persistent storage.
- Both paths must be writable by the backend service account.
- Back up the database and uploads together; see `DATABASE_BACKUP_AND_RESTORE.md`.

## Environment variables

See `.env.example`. Only variables actually read by the application are listed there. There is no `COATGUARD_SESSION_SECRET`; sessions are random tokens stored as SHA-256 hashes.

## Troubleshooting

- `ModuleNotFoundError: No module named 'backend'`: start Uvicorn from the repo root as `backend.main:app`, not from inside `backend/`.
- Frontend API errors: verify the reverse proxy strips `/api/backend` correctly and forwards to port 8000.
- Login loops/401s: verify cookies are same-origin, `COATGUARD_COOKIE_SECURE=true` only on HTTPS, and the proxy preserves the `Host`/cookie path.
- Rate limits too strict/loose: adjust `COATGUARD_MAX_LOGIN_FAILURES`, `COATGUARD_LOGIN_WINDOW_SECONDS`, `COATGUARD_MAX_IP_LOGIN_FAILURES`; remember limits are per process.
