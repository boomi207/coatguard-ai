# CoatGuard AI Database Backup and Restore

## What to back up

Back up both together:

1. SQLite database: default `<repo>/data/coatguard.db`, or `COATGUARD_DB` if set.
2. Upload directory: default `<repo>/uploads`, or `COATGUARD_UPLOAD_DIR` if set.

Inspection records reference image filenames stored in the upload directory. Restoring one without the other can leave broken image links or orphaned files.

## Backup procedure

Preferred online backup for SQLite:

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3, pathlib, shutil, os; src=os.environ.get('COATGUARD_DB','data/coatguard.db'); dst=pathlib.Path('backups')/('coatguard-'+__import__('datetime').datetime.now().strftime('%Y%m%d-%H%M%S')+'.db'); dst.parent.mkdir(exist_ok=True); src_conn=sqlite3.connect(src); dst_conn=sqlite3.connect(dst); src_conn.backup(dst_conn); dst_conn.close(); src_conn.close(); print(dst)"
```

Then copy the upload directory to the same backup location:

```powershell
robocopy "C:\path\to\uploads" "C:\path\to\backup\uploads" /E /COPY:DAT
```

Keep backups on separate storage from the live database.

## Restore procedure

1. Stop the backend so SQLite is not written during restore.
2. Copy the backup database to the configured `COATGUARD_DB` path.
3. Copy the backup upload directory to the configured `COATGUARD_UPLOAD_DIR` path, or merge carefully so existing referenced files are not removed.
4. Start the backend and verify `/api/backend/health`.
5. Verify a known inspection image loads and review history still appears.

## Safety rules

- Never restore by deleting the live DB/uploads first; copy to a staging path and verify.
- Do not run restore while uvicorn is writing.
- Do not edit `inspection_id` values or delete `inspection_reviews`; history must remain immutable.
- SQLite is single-writer; avoid concurrent restores/writes.
