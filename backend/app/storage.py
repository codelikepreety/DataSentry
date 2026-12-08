"""File storage for datasets and their versions.

Each dataset lives in its own folder:
    storage/<uuid>/meta.json   - filename and version history
    storage/<uuid>/v<N>.csv    - one file per version (v0 is the raw upload)
"""
import json
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(
    os.environ.get("DATASENTRY_STORAGE")
    or Path(__file__).resolve().parent.parent / "storage"
)


class NotFound(Exception):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _dir(dataset_id: str) -> Path:
    # Only real UUIDs are accepted, so the id can never escape ROOT.
    try:
        safe = str(uuid.UUID(dataset_id))
    except (ValueError, AttributeError, TypeError):
        raise NotFound("Dataset not found")
    path = ROOT / safe
    if not path.is_dir():
        raise NotFound("Dataset not found")
    return path


def _entry(version, action, feature, description, df) -> dict:
    return {
        "version": version,
        "action": action,
        "feature": feature,
        "description": description,
        "timestamp": _now(),
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
    }


def load_meta(dataset_id: str) -> dict:
    return json.loads((_dir(dataset_id) / "meta.json").read_text(encoding="utf-8"))


def _save_meta(dataset_id: str, meta: dict) -> None:
    path = _dir(dataset_id) / "meta.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    tmp.replace(path)


def create(filename: str, df: pd.DataFrame) -> dict:
    dataset_id = str(uuid.uuid4())
    path = ROOT / dataset_id
    path.mkdir(parents=True)
    df.to_csv(path / "v0.csv", index=False)
    meta = {
        "dataset_id": dataset_id,
        "filename": filename,
        "created_at": _now(),
        "versions": [_entry(0, "upload", None, "Original upload", df)],
    }
    _save_meta(dataset_id, meta)
    return meta


def version_path(dataset_id: str, version: int | None = None) -> tuple[Path, int]:
    meta = load_meta(dataset_id)
    known = [v["version"] for v in meta["versions"]]
    if version is None:
        version = known[-1]
    elif version not in known:
        raise NotFound(f"Version v{version} not found")
    return _dir(dataset_id) / f"v{version}.csv", version


def read(dataset_id: str, version: int | None = None) -> pd.DataFrame:
    path, _ = version_path(dataset_id, version)
    return pd.read_csv(path)


def add_version(dataset_id, df, action, feature, description) -> dict:
    meta = load_meta(dataset_id)
    number = meta["versions"][-1]["version"] + 1
    df.to_csv(_dir(dataset_id) / f"v{number}.csv", index=False)
    entry = _entry(number, action, feature, description, df)
    meta["versions"].append(entry)
    _save_meta(dataset_id, meta)
    return entry


def undo(dataset_id: str) -> dict:
    """Remove the latest version. The raw upload (v0) can never be removed."""
    meta = load_meta(dataset_id)
    if len(meta["versions"]) <= 1:
        raise ValueError("Nothing to undo")
    removed = meta["versions"].pop()
    _save_meta(dataset_id, meta)
    (_dir(dataset_id) / f"v{removed['version']}.csv").unlink(missing_ok=True)
    return removed


def rollback(dataset_id: str, version: int) -> dict:
    """Restore an older version by copying it forward as a new version."""
    source, version = version_path(dataset_id, version)
    meta = load_meta(dataset_id)
    if version == meta["versions"][-1]["version"]:
        raise ValueError(f"v{version} is already the current version")
    number = meta["versions"][-1]["version"] + 1
    shutil.copyfile(source, _dir(dataset_id) / f"v{number}.csv")
    df = pd.read_csv(source)
    entry = _entry(number, "rollback", None, f"Restored v{version}", df)
    meta["versions"].append(entry)
    _save_meta(dataset_id, meta)
    return entry
