# CoatGuard AI

AI-assisted quality inspection for painted components.

An inspector uploads a photo of a painted part. The backend stores it, the system
marks candidate defect regions, and the inspector makes the final decision. The
inspector's decision is saved separately from any AI prediction.

## Honest status

| Feature | Status |
|---|---|
| Image upload with validation (type, size, real image content) | Working |
| Backend storage (FastAPI + SQLite) | Working |
| Inspection records, review (Accepted / Rejected / Corrected), history | Working |
| Candidate defect regions (image processing, not AI) | Working, tested on one real photo only |
| Dataset audit and gated training scripts | Working |
| Trained AI model | **Not trained yet** (needs real labelled photos) |

The app never shows an AI prediction unless a real trained model file exists.
Candidate regions come from image processing. They can also be reflections,
edges or dirt, so the inspector must confirm every mark.

## Requirements

- Windows, Python 3.10 or newer
- Node.js 20.19 or newer (or 22.12+) and npm

## Setup (first time)

Open PowerShell in the project folder, then run these one at a time:

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
npm install
```

## Run

You need two terminals, both inside the project folder. Activate `.venv` in the
backend terminal; the frontend terminal only needs Node.js/npm.

Terminal 1 (backend):

```powershell
python -m uvicorn backend.main:app --reload
```

Terminal 2 (frontend):

```powershell
npm run dev
```

- React app: http://localhost:5173
- Backend API docs: http://127.0.0.1:8000/docs

The Vite dev server proxies `/api/backend` to the FastAPI backend, so the React
app and API can run on different ports during development.

## How to use

1. Image Upload: choose a JPG or PNG, then click Continue to Inspection.
2. Inspection: see the photo, the AI status and the numbered candidate regions.
3. Review: choose a decision, enter your name, add notes, save.
4. History: search and filter all saved inspections.

Data is stored in `data/coatguard.db`. Uploaded photos are in `uploads/`.

## Tests

These checks use temporary data and do not need the backend running:

```powershell
python tests\test_database.py
python tests\test_image_processing.py
python tests\test_auth.py
```

The API checks need the backend running and a test account password:

```powershell
$env:COATGUARD_TEST_PASSWORD = "your-test-password-123"
python tests\test_api.py
python tests\test_inspections_api.py
python tests\test_ai_api.py
```

## Training a model (later)

Training needs real labelled photographs. Do not train on a handful of images.

1. Install training packages: `python -m pip install -r requirements-train.txt`
2. Put photos in `training_data\clean`, `scratches`, `chips`, `scuffs`, `mixed`.
3. Check the data: `python ml\audit_dataset.py`
4. Train: `python ml\train.py`

Training is refused unless the audit passes. At least 20 photos per class gives a
trial model, flagged "NOT RELIABLE". At least 100 per class and enough test
images give a model that is not flagged. Results are saved in `models/` with
accuracy, precision, recall, F1 and a confusion matrix.

## Project layout

```text
index.html, main.tsx, components/, lib/, styles.css, vite.config.mjs
                 Canonical React + Vite frontend (repository root)
frontend/         Stale duplicate React copy — do not run; kept for reference
app.py            Legacy Streamlit entry point — currently broken/not maintained
backend/          FastAPI app, database, auth, highlight and inference code
ml/               dataset audit and training scripts
tests/            automated checks
training_data/    your labelled photos (class folders)
models/           trained model (created by training)
data/             SQLite database
uploads/          uploaded photos
```