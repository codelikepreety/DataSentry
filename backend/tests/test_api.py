import io

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import storage
from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "ROOT", tmp_path)
    return TestClient(app)


def sample_csv() -> bytes:
    rng = np.random.default_rng(0)
    n = 200
    age = rng.normal(40, 10, n).round(1)
    income = np.exp(rng.normal(10, 1, n)).round(2)          # skewed
    churn = (rng.random(n) > 0.5).astype(int)
    df = pd.DataFrame({
        "customer_id": [f"C{i:05d}" for i in range(n)],     # ID-like
        "age": age,
        "age_months": age * 12,                             # collinear with age
        "income": income,
        "city": rng.choice(["Pune", "Delhi", "Goa"], n),
        "country": "IN",                                    # constant
        "churn_copy": churn * 2.0 + rng.normal(0, 0.01, n),  # leaks the target
        "churn": churn,
    })
    df.loc[:29, "age"] = np.nan
    df.loc[5:14, "city"] = None
    df = pd.concat([df, df.iloc[50:60]], ignore_index=True)  # duplicates
    return df.to_csv(index=False).encode()


def upload(client) -> str:
    r = client.post("/api/datasets", files={"file": ("sample.csv", sample_csv(), "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()["dataset_id"]


def recs_by_feature(data):
    return {r["feature"]: r for r in data["analysis"]["recommendations"]}


def test_rejects_non_csv_and_empty(client):
    assert client.post("/api/datasets", files={"file": ("a.txt", b"x", "text/plain")}).status_code == 400
    assert client.post("/api/datasets", files={"file": ("a.csv", b"", "text/csv")}).status_code == 400


def test_bad_ids_are_404(client):
    assert client.get("/api/datasets/not-a-uuid/analysis").status_code == 404
    assert client.get("/api/datasets/00000000-0000-0000-0000-000000000000/analysis").status_code == 404


def test_analysis_finds_the_planted_problems(client):
    ds = upload(client)
    data = client.get(f"/api/datasets/{ds}/analysis", params={"target": "churn"}).json()
    a = data["analysis"]
    labels = {f["name"]: f["label"] for f in a["features"]}
    recs = recs_by_feature(data)

    assert 0 < a["quality_score"] < 100
    assert labels["customer_id"] == "Leakage-Prone"
    assert labels["churn_copy"] == "Leakage-Prone"
    assert labels["country"] == "High Risk"
    assert labels["churn"] == "Target"
    assert recs[None]["action"] == "drop_duplicates"
    assert recs["customer_id"]["action"] == "drop_feature"
    assert recs["country"]["action"] == "drop_feature"
    assert recs["age"]["action"] in ("mean_impute", "median_impute")
    assert recs["city"]["action"] == "mode_impute"
    assert recs["income"]["action"] == "log_transform"
    assert "churn" not in recs
    vif = {f["name"]: f["vif"] for f in a["features"]}
    assert vif["age_months"] > 10
    # age has missing values to fix first, so the collinear pair is resolved via age_months
    assert recs["age_months"]["action"] == "drop_feature"


def test_dropping_a_risky_feature_never_lowers_the_score(client):
    ds = upload(client)
    url = f"/api/datasets/{ds}"
    params = {"target": "churn"}
    before = client.get(f"{url}/analysis", params=params).json()["analysis"]["quality_score"]
    for feature in ("customer_id", "churn_copy", "age_months"):
        client.post(f"{url}/actions", json={"action": "drop_feature", "feature": feature})
        after = client.get(f"{url}/analysis", params=params).json()["analysis"]["quality_score"]
        assert after >= before, feature
        before = after


def test_binary_file_named_csv_is_rejected(client):
    r = client.post("/api/datasets", files={"file": ("fake.csv", bytes([0x89, 0x50, 0x4E, 0x47, 13, 10, 0x1A, 10]), "text/csv")})
    assert r.status_code == 400


def test_actions_undo_and_rollback(client):
    ds = upload(client)
    url = f"/api/datasets/{ds}"
    start = client.get(f"{url}/analysis").json()["analysis"]["quality_score"]

    steps = [("drop_duplicates", None), ("drop_feature", "country"), ("drop_feature", "customer_id"),
             ("median_impute", "age"), ("mode_impute", "city"), ("log_transform", "income"),
             ("drop_feature", "age_months"), ("standard_scale", "age"), ("clip_outliers", "income"),
             ("drop_missing_rows", "city"), ("mean_impute", "age")]
    for action, feature in steps:
        r = client.post(f"{url}/actions", json={"action": action, "feature": feature})
        assert r.status_code == 200, r.text

    data = client.get(f"{url}/analysis").json()
    assert data["version"] == len(steps)            # works past v9
    assert data["analysis"]["quality_score"] > start
    assert data["baseline"]["quality_score"] == start
    assert data["analysis"]["metrics"]["missing_ratio"] == 0

    undone = client.post(f"{url}/undo").json()
    assert undone["version"] == len(steps)
    assert client.get(f"{url}/analysis").json()["version"] == len(steps) - 1

    r = client.post(f"{url}/rollback", json={"version": 0})
    assert r.status_code == 200
    data = client.get(f"{url}/analysis").json()
    assert data["analysis"]["quality_score"] == start
    assert "country" in data["column_names"]
    assert client.post(f"{url}/rollback", json={"version": 999}).status_code == 404


def test_bad_actions_are_400(client):
    ds = upload(client)
    url = f"/api/datasets/{ds}/actions"
    assert client.post(url, json={"action": "explode", "feature": "age"}).status_code == 400
    assert client.post(url, json={"action": "drop_feature", "feature": "nope"}).status_code == 400
    assert client.post(url, json={"action": "mean_impute", "feature": "city"}).status_code == 400
    assert client.post(f"/api/datasets/{ds}/undo").status_code == 400


def test_download_and_reports(client):
    ds = upload(client)
    url = f"/api/datasets/{ds}"
    client.post(f"{url}/actions", json={"action": "drop_feature", "feature": "country"})

    latest = pd.read_csv(io.BytesIO(client.get(f"{url}/download").content))
    raw = pd.read_csv(io.BytesIO(client.get(f"{url}/download", params={"version": 0}).content))
    assert "country" not in latest.columns and "country" in raw.columns

    assert client.get(f"{url}/report.json", params={"target": "churn"}).json()["analysis"]["target"] == "churn"
    pdf = client.get(f"{url}/report.pdf", params={"target": "churn"})
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_password_gate(client, monkeypatch):
    monkeypatch.setenv("DATASENTRY_PASSWORD", "test-only-password")
    good = {"Authorization": "Bearer test-only-password"}
    bad = {"Authorization": "Bearer wrong"}
    files = {"file": ("sample.csv", sample_csv(), "text/csv")}

    assert client.get("/api/health").status_code == 200
    assert client.get("/api/auth").json() == {"required": True, "ok": False}
    assert client.get("/api/auth", headers=good).json() == {"required": True, "ok": True}
    assert client.post("/api/datasets", files=files).status_code == 401
    assert client.post("/api/datasets", files=files, headers=bad).status_code == 401

    ds = client.post("/api/datasets", files=files, headers=good).json()["dataset_id"]
    assert client.get(f"/api/datasets/{ds}/analysis").status_code == 401
    assert client.get(f"/api/datasets/{ds}/download").status_code == 401
    assert client.get(f"/api/datasets/{ds}/analysis", headers=good).status_code == 200

    # Browsers send a preflight without the password; it must not be blocked.
    pre = client.options("/api/datasets", headers={
        "Origin": "https://example.test", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization"})
    assert pre.status_code == 200
    denied = client.get(f"/api/datasets/{ds}/analysis", headers={"Origin": "https://example.test"})
    assert denied.status_code == 401 and "access-control-allow-origin" in denied.headers
