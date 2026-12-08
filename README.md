# DataSentry

Check a CSV before you train a model on it. DataSentry gives the dataset a quality score, shows which
features are risky, and fixes them one click at a time. Every fix is a new version, so anything can be
undone.

**Try it:** https://data-sentry-six.vercel.app

The first load can take about a minute while the free server wakes up. No sign-up needed; click
**Try sample data** to see it work without a file of your own.

![DataSentry landing screen with an upload area and a Try sample data button](docs/images/landing.jpg)

## What you get

**A quality score from 0 to 100**, with the points lost to each problem shown separately.

![Score of 77 with tiles for missing cells, duplicate rows, constant columns, skew, outliers and risky features](docs/images/score.jpg)

**Recommendations you can apply in one click.** Most offer alternatives, such as filling missing values
with the median instead of the mean.

![List of recommendations, each with an impact label and an Apply button](docs/images/recommendations.jpg)

**A label and a reason for every feature**, plus the version history and downloads: the cleaned CSV, a
PDF report and a JSON report.

![Feature table with labels such as Leakage-Prone, High Risk and Needs Cleaning, and the history section](docs/images/features.jpg)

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

Each feature gets one label:

| Label | Meaning |
| --- | --- |
| Safe | Nothing found |
| Needs Cleaning | Missing values, skew or outliers |
| High Risk | Constant, mostly empty, or nearly a copy of other features |
| Leakage-Prone | Looks like an ID, or gives away the target |
| Target | The column you chose to predict |

### Score

```
score = 100 − 25·√missing − 15·√duplicates − 15·constant − 15·skewed − 10·outliers − 20·risky
```

Each term is a share between 0 and 1. "Risky" is the share of columns that are ID-like, leak the target
or are multicollinear, so removing one never lowers the score.

### Fixes

Drop a feature, fill missing values (median, mean or most common value), drop rows with missing values,
log transform, clip outliers, standard scale, drop duplicate rows.

Undo removes the latest version. Restore copies any earlier version forward as a new one, so no history
is lost.

## Run it locally

You need Python 3.11+ and Node 20+.

Backend:

```
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Frontend, in a second terminal:

```
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The dev server forwards `/api` to the backend on port 8000.

Run the tests with `python -m pytest` inside `backend`.

## Project layout

```
backend/
  app/
    main.py        API routes, optional password check, caching
    analysis.py    scoring, feature labels, recommendations
    actions.py     the fixes
    storage.py     dataset files and version history
    report.py      PDF report
  tests/
frontend/
  src/             React app (Vite)
  public/          sample data used by "Try sample data"
sample/            the same sample CSV (made-up data with planted problems)
render.yaml        backend hosting config
```

## API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/datasets` | Upload a CSV (form field `file`) |
| GET | `/api/datasets/{id}/analysis?target=` | Score, features, recommendations, history |
| POST | `/api/datasets/{id}/actions` | Apply a fix: `{"action": "...", "feature": "..."}` |
| POST | `/api/datasets/{id}/undo` | Remove the latest version |
| POST | `/api/datasets/{id}/rollback` | Restore a version: `{"version": 0}` |
| GET | `/api/datasets/{id}/download?version=` | CSV of a version (latest by default) |
| GET | `/api/datasets/{id}/report.pdf`, `report.json` | Reports |
| GET | `/api/health` | Health check |

Actions: `drop_feature`, `median_impute`, `mean_impute`, `mode_impute`, `drop_missing_rows`,
`log_transform`, `clip_outliers`, `standard_scale`, `drop_duplicates`.

Interactive docs are at `/docs` on the backend.

## Hosting

The live app runs the backend on Render and the frontend on Vercel.

1. **Render:** New → Blueprint → pick the repo. It reads `render.yaml`. Note the service URL.
2. **Vercel:** Add New → Project → import the repo. Set Root Directory to `frontend` and add the
   environment variable `VITE_API_URL` with the Render URL (no trailing slash).

Vercel redeploys on every push. If Render does not, use Manual Deploy → Deploy latest commit.

Settings, all optional and set on the backend host:

| Variable | Effect |
| --- | --- |
| `DATASENTRY_PASSWORD` | Require this password before the app can be used |
| `DATASENTRY_CORS_ORIGINS` | Sites allowed to call the API (default: any) |
| `DATASENTRY_STORAGE` | Folder for uploaded files |

Never put secrets in the repo. `.gitignore` already excludes `.env` files and host key folders.

## Good to know

- Files up to 50 MB. An 87,000-row, 38-column file analyses in about 4 seconds on the free server.
- Uploads are temporary on the free server: they are removed when it restarts or goes to sleep. Download
  your cleaned CSV before you leave.
- Each upload gets a random ID, and only someone with that ID can read the file.
- The app remembers your dataset for the current browser tab only. A new tab starts fresh.

## Licence

All rights reserved. The code is public to read, not to copy or reuse. See [LICENSE](LICENSE).
