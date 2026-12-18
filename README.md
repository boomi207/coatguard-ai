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

## Setup (first time)

Open PowerShell in the project folder, then run these one at a time:

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

## Run

You need two terminals, both inside the project folder with `.venv` active.

Terminal 1 (backend):

```powershell
python -m uvicorn backend.main:app --reload
```

Terminal 2 (frontend):

```powershell
python -m streamlit run app.py
```

- Backend API docs: http://127.0.0.1:8000/docs
- App: http://localhost:8501

## How to use

1. Image Upload: choose a JPG or PNG, then click Continue to Inspection.
2. Inspection: see the photo, the AI status and the numbered candidate regions.
3. Review: choose a decision, enter your name, add notes, save.
4. History: search and filter all saved inspections.

Data is stored in `data/coatguard.db`. Uploaded photos are in `uploads/`.

## Tests

With the backend stopped, run:

```powershell
python tests\test_api.py
python tests\test_database.py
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
app.py            Streamlit entry point
frontend/         Streamlit pages and backend client
backend/          FastAPI app, database, highlight and inference code
ml/               dataset audit and training scripts
tests/            automated checks
training_data/    your labelled photos (class folders)
models/           trained model (created by training)
data/             SQLite database
uploads/          uploaded photos
```