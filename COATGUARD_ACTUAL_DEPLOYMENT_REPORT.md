# CoatGuard AI — Actual Deployment Report

Final status: **DEPLOYMENT BLOCKED**

Reason: no deployment platform account, domain, credentials, payment method, or MCP deployment integration is available in this environment. I did not create external accounts, did not purchase services, and did not invent a live URL. The application remains verified locally as **READY WITH MANUAL CONFIGURATION REQUIRED**.

## What was checked

- Deployment docs: `DEPLOYMENT_GUIDE.md`, `PRODUCTION_ENVIRONMENT_CHECKLIST.md`, `DATABASE_BACKUP_AND_RESTORE.md`, `DEPLOYMENT_SECURITY_CHECKLIST.md`, `DEPLOYMENT_LIMITATIONS.md`, `COATGUARD_FINAL_DEPLOYMENT_PREPARATION_REPORT.md`.
- Source/config: `backend/main.py`, `backend/auth.py`, `backend/database.py`, `backend/inspections.py`, `lib/api.ts`, `vite.config.mjs`, `package.json`, `requirements.txt`, `.env.example`.
- Deployment assets: no `Dockerfile`, `docker-compose`, `render.yaml`, `fly.toml`, `vercel.json`, `netlify.toml`, nginx/Caddy/systemd files found.
- MCP servers: none configured.

## Hosting platform decision

No platform was deployed. Recommended target:

- **Primary:** one Ubuntu/Linux VM or container with persistent block storage, nginx/Caddy reverse proxy, one Uvicorn worker, static `dist/` hosting, HTTPS via Let’s Encrypt.
- **Free option:** Oracle Cloud Always Free VM is the only genuinely free option I would consider because it can provide persistent compute/storage. It still requires an account, manual approval/credit-card verification, and capacity may be unavailable.
- **Not suitable:** Render/Railway/Fly free tiers for this app unless persistent disk is confirmed, because SQLite and uploads must survive restarts. Static-only hosts cannot run FastAPI.

## Deployment architecture required

Frontend calls same-origin `/api/backend`. Reverse proxy must:

```text
/api/backend/*  ->  http://127.0.0.1:8000/*   # strip /api/backend prefix
```

Serve `dist/` for all other paths. Preserve `Host`, cookies, and request bodies; allow uploads up to at least 10 MB plus overhead.

## URLs

- Frontend URL: **none — not deployed**
- Backend health URL: **none — not deployed**

Only local verification was performed previously; no public URL exists to report.

## Configuration performed

None on a live host. Prepared configuration only:

- `.env.example` with real supported vars: `COATGUARD_DB`, `COATGUARD_UPLOAD_DIR`, `COATGUARD_COOKIE_SECURE`, login rate-limit vars, `COATGUARD_TRUSTED_PROXY_IPS`, and `COATGUARD_API_URL` for Vite dev/preview only.
- No `COATGUARD_SESSION_SECRET` exists or was invented.

## Persistent storage details

Required persistent paths:

- `COATGUARD_DB` → SQLite DB, default `<repo>/data/coatguard.db`
- `COATGUARD_UPLOAD_DIR` → images, default `<repo>/uploads`

Both must be on persistent storage, writable by the backend service account, included in backups, and never placed on ephemeral serverless storage.

## Security configuration

Documented but not applied to a live host:

- HTTPS required; set `COATGUARD_COOKIE_SECURE=true`.
- Keep backend private behind reverse proxy.
- Restrict/disable `/docs` and `/openapi.json` if policy requires.
- Keep same-origin `/api/backend` proxying; no wildcard CORS.
- One Uvicorn worker for SQLite/process-local limits.

## Test results

Local verified results from deployment preparation remain valid:

- Backend unit/API suites all passed on isolated temp DB/uploads.
- Frontend tests, TypeScript check, and production build passed.
- No live deployment tests could be run because no live app exists.

## Restart persistence results

Not tested on a deployed host. Local code supports persistence when `COATGUARD_DB` and `COATGUARD_UPLOAD_DIR` point to persistent storage; inspection IDs use durable counters and review history is transactional.

## Remaining limitations

See `DEPLOYMENT_LIMITATIONS.md`: SQLite single-writer, process-local rate limits/upload ownership, secure-cookie/docs/CORS env configuration, heuristic AI limitations, CGA-008 legacy upload names, and manual backup/licensing tasks.

## Manual actions required — beginner-friendly steps

You must do these because they require your account/credentials/domain.

### A. Choose and create the host

1. Create an Oracle Cloud Always Free account **or** any small Ubuntu VPS you control.
2. Create one Ubuntu VM.
3. Note the public IP and SSH login.
4. Point a domain to that IP, or use the provider’s temporary hostname for testing only.

### B. Prepare files on Windows PowerShell

From `C:\Users\hi\Desktop\CoatGuard AI\painted-component-inspection`:

```powershell
npm.cmd run build
# optional: create a zip of the repo excluding node_modules/.venv/data/uploads real data
```

Upload the source to the VM with `scp`/SFTP or Git if you use a private repo. Do not upload real `data/coatguard.db` or real `uploads/` unless you intend to migrate production data.

### C. On the Ubuntu VM

```bash
sudo apt update && sudo apt install -y python3-venv python3-pip nginx certbot python3-certbot-nginx
cd /opt/coatguard
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
npm ci || npm install
npm run build
```

Create `/opt/coatguard/.env` or export env vars for the service:

```bash
COATGUARD_DB=/opt/coatguard/data/coatguard.db
COATGUARD_UPLOAD_DIR=/opt/coatguard/uploads
COATGUARD_COOKIE_SECURE=true
COATGUARD_TRUSTED_PROXY_IPS=127.0.0.1
```

Run backend:

```bash
cd /opt/coatguard
. .venv/bin/activate
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
```

For persistence, install a systemd unit for uvicorn and nginx for HTTPS/static/proxy. Nginx must proxy `/api/backend/` to `http://127.0.0.1:8000/` with the prefix stripped and serve `/opt/coatguard/dist` for the frontend.

### D. Verify after manual deployment

Check `/api/backend/health`, login, upload, inspection creation, review, history, image preview, HTTPS, and restart persistence using a test account/image only.

## Final result in simple language

The app is ready to deploy, but I cannot make it live by myself because that needs your hosting account, domain, and credentials. The blocker is account/access, not a code defect.
