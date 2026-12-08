# DataSentry

Check a CSV before you train a model on it. DataSentry scores the dataset from 0 to 100, labels each
feature (Safe, Needs Cleaning, High Risk, Leakage-Prone), suggests fixes, and lets you apply them one
click at a time. Every change is a new version, so you can undo or restore any earlier one.

## What it checks

| Check | How |
| --- | --- |
| Missing values | Share of empty cells; per-feature percentage |
| Duplicate rows | Fully identical rows |
| Constant columns | One distinct value or none |
| Skew | Numeric columns with absolute skew above 1 |
| Outliers | More than 5% of values outside 1.5 × IQR |
| ID-like columns | Nearly one distinct value per row |
| Target leakage | Correlation with the target above 0.9 (numeric or two-class targets) |
| Multicollinearity | Variance inflation factor (VIF) above 10 |

Score = 100 − 30·√missing − 20·√duplicates − 20·constant − 15·skewed − 15·outliers, where each term is
a share between 0 and 1. The app shows how many points each one cost.

Fixes: drop feature, fill missing (median, mean, most common value), drop rows with missing values,
log transform, clip outliers, standard scale, drop duplicate rows.

## Run it

Backend (Python 3.11+):

```
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Frontend (Node 20+), in a second terminal:

```
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The dev server forwards `/api` to the backend on port 8000.
Try it with `sample/customers.csv` (made-up data with planted problems; pick `churn` as the target).

Tests: `cd backend && python -m pytest`

## API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/datasets` | Upload a CSV (form field `file`) |
| GET | `/api/datasets/{id}/analysis?target=` | Score, features, recommendations, history |
| POST | `/api/datasets/{id}/actions` | Apply a fix: `{"action": "...", "feature": "..."}` |
| POST | `/api/datasets/{id}/undo` | Remove the latest version |
| POST | `/api/datasets/{id}/rollback` | Restore a version: `{"version": 0}` |
| GET | `/api/datasets/{id}/download?version=` | CSV of a version (latest by default) |
| GET | `/api/datasets/{id}/report.pdf` / `report.json` | Reports |

Interactive docs: http://localhost:8000/docs

## Deploy

Backend on Render, frontend on Vercel.

1. **Render:** New → Blueprint → pick this repo. It reads `render.yaml`. When asked for
   `DATASENTRY_PASSWORD`, type a password of your own. Note the service URL when it is live.
2. **Vercel:** Add New → Project → import this repo. Set Root Directory to `frontend` and add the
   environment variable `VITE_API_URL` with the Render URL (no trailing slash). Deploy.

Open the Vercel URL and enter the password.

## Password

Set `DATASENTRY_PASSWORD` on the backend to require a password for every request. It lives only in
the host's settings, never in this repo. Without it the API is open, which is fine on your own machine.
The browser keeps the password for the current tab only and sends it as a header.

## Notes

- Uploads are stored as files in `backend/storage/` (git-ignored). Set `DATASENTRY_STORAGE` to move it.
- On Render's free plan the disk is temporary: uploads are lost when the service restarts or sleeps,
  and the first request after a sleep takes about a minute.
- There is no limit on password attempts, so choose a long password.
- `DATASENTRY_CORS_ORIGINS` (default `*`) can restrict which sites may call the API.
