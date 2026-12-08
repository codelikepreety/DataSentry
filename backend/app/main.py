"""DataSentry API."""
import hmac
import io
import json
import os
import re
from functools import lru_cache

import pandas as pd
from fastapi import FastAPI, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import actions, storage
from .analysis import analyze
from .report import build_pdf

MAX_UPLOAD_BYTES = 50 * 1024 * 1024

app = FastAPI(title="DataSentry", version="0.1.0")

OPEN_PATHS = {"/api/health", "/api/auth"}


def _authorized(request: Request) -> bool:
    """True when no password is configured or the request carries the right one."""
    password = os.environ.get("DATASENTRY_PASSWORD")
    if not password:
        return True
    scheme, _, given = request.headers.get("authorization", "").partition(" ")
    return scheme.lower() == "bearer" and hmac.compare_digest(given.encode(), password.encode())


@app.middleware("http")
async def require_password(request: Request, call_next):
    path = request.url.path
    if (request.method != "OPTIONS" and path.startswith("/api/")
            and path not in OPEN_PATHS and not _authorized(request)):
        return JSONResponse({"detail": "Password required"}, status_code=401)
    return await call_next(request)


# Added after the password check so it wraps it: 401 replies also get CORS headers.
# The API uses a header, not cookies, so allowing any origin by default is safe.
origins = os.environ.get("DATASENTRY_CORS_ORIGINS", "*")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in origins.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


@app.exception_handler(storage.NotFound)
def _not_found(_, exc):
    return Response(json.dumps({"detail": str(exc)}), status_code=404, media_type="application/json")


class ActionRequest(BaseModel):
    action: str
    feature: str | None = None


class RollbackRequest(BaseModel):
    version: int


def _parse_csv(data: bytes) -> pd.DataFrame:
    # Text files do not contain control bytes other than tab and line breaks.
    if any(b < 32 and b not in (9, 10, 13) for b in data[:8192]):
        raise HTTPException(400, "This does not look like a CSV file")
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            df = pd.read_csv(io.BytesIO(data), encoding=encoding)
            break
        except UnicodeDecodeError:
            continue
        except Exception:
            raise HTTPException(400, "Could not read this file as CSV")
    if df.shape[1] == 0 or df.shape[0] == 0:
        raise HTTPException(400, "The CSV has no data")
    df.columns = [str(c).strip() for c in df.columns]
    return df


@lru_cache(maxsize=64)
def _analysis(path: str, modified: int, target: str | None) -> tuple[dict, tuple]:
    """Analysis of one version file. `modified` makes a rewritten file a new cache entry."""
    df = _frame(path, modified)
    return analyze(df, target), tuple(df.columns)


_last_frame: tuple | None = None


def _frame(path: str, modified: int) -> pd.DataFrame:
    """Read a version file, keeping the most recent one in memory.

    Switching the target or applying a fix re-reads the same file, and parsing
    is the slow part on a small server. Only one modest-sized file is kept.
    """
    global _last_frame
    if _last_frame and _last_frame[:2] == (path, modified):
        return _last_frame[2]
    df = pd.read_csv(path)
    if os.path.getsize(path) <= 25 * 1024 * 1024:
        _last_frame = (path, modified, df)
    return df


def _cached(dataset_id: str, version: int | None, target: str | None) -> tuple[dict, tuple]:
    path, _ = storage.version_path(dataset_id, version)
    return _analysis(str(path), path.stat().st_mtime_ns, target)


def _payload(dataset_id: str, target: str | None) -> dict:
    meta = storage.load_meta(dataset_id)
    current, columns = _cached(dataset_id, None, target)
    latest = meta["versions"][-1]["version"]
    base = current if latest == 0 else _cached(dataset_id, 0, None)[0]
    return {
        "dataset_id": meta["dataset_id"],
        "filename": meta["filename"],
        "version": latest,
        "column_names": list(columns),
        "analysis": current,
        "baseline": {k: base[k] for k in ("quality_score", "metrics", "rows", "columns")},
        "history": meta["versions"],
    }


def _stem(filename: str) -> str:
    stem = re.sub(r"\.csv$", "", filename, flags=re.I)
    return re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_") or "dataset"


def _attachment(name: str) -> dict:
    return {"Content-Disposition": f'attachment; filename="{name}"'}


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/auth")
def auth(request: Request):
    """Tells the frontend whether a password is needed and whether the one it sent is right."""
    return {"required": bool(os.environ.get("DATASENTRY_PASSWORD")), "ok": _authorized(request)}


@app.post("/api/datasets")
def upload(file: UploadFile = File(...)):
    name = os.path.basename(file.filename or "dataset.csv")
    if not name.lower().endswith(".csv"):
        raise HTTPException(400, "Only .csv files are supported")
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File is larger than 50 MB")
    df = _parse_csv(data)
    meta = storage.create(name, df)
    return {"dataset_id": meta["dataset_id"], "filename": name,
            "rows": int(df.shape[0]), "columns": int(df.shape[1]),
            "column_names": list(df.columns)}


@app.get("/api/datasets/{dataset_id}/analysis")
def analysis(dataset_id: str, target: str | None = Query(None)):
    return _payload(dataset_id, target)


@app.post("/api/datasets/{dataset_id}/actions")
def run_action(dataset_id: str, body: ActionRequest):
    path, _ = storage.version_path(dataset_id)
    df = _frame(str(path), path.stat().st_mtime_ns)
    try:
        new_df, description = actions.apply(df, body.action, body.feature)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return storage.add_version(dataset_id, new_df, body.action, body.feature, description)


@app.post("/api/datasets/{dataset_id}/undo")
def undo(dataset_id: str):
    try:
        return storage.undo(dataset_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/datasets/{dataset_id}/rollback")
def rollback(dataset_id: str, body: RollbackRequest):
    try:
        return storage.rollback(dataset_id, body.version)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.get("/api/datasets/{dataset_id}/download")
def download(dataset_id: str, version: int | None = Query(None)):
    path, version = storage.version_path(dataset_id, version)
    name = f"{_stem(storage.load_meta(dataset_id)['filename'])}_v{version}.csv"
    return Response(path.read_bytes(), media_type="text/csv", headers=_attachment(name))


@app.get("/api/datasets/{dataset_id}/report.json")
def report_json(dataset_id: str, target: str | None = Query(None)):
    payload = _payload(dataset_id, target)
    name = f"{_stem(payload['filename'])}_report.json"
    return Response(json.dumps(payload, indent=2), media_type="application/json",
                    headers=_attachment(name))


@app.get("/api/datasets/{dataset_id}/report.pdf")
def report_pdf(dataset_id: str, target: str | None = Query(None)):
    payload = _payload(dataset_id, target)
    name = f"{_stem(payload['filename'])}_report.pdf"
    return Response(build_pdf(payload), media_type="application/pdf", headers=_attachment(name))
