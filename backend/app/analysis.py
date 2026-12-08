"""Quality scoring, per-feature risk labels and recommendations."""
import math

import numpy as np
import pandas as pd

# Thresholds
HIGH_MISSING_PCT = 20.0     # "high missingness" flag
DROP_MISSING_PCT = 60.0     # too empty to be worth imputing
SKEW_LIMIT = 1.0
OUTLIER_PCT_LIMIT = 5.0     # % of values outside 1.5 * IQR
TARGET_CORR_LIMIT = 0.9
VIF_LIMIT = 10.0
ID_UNIQUE_RATIO = 0.95
MIN_DISTINCT_FOR_SHAPE = 10  # skew/outlier checks need a continuous-ish column
VIF_MAX_ROWS = 50_000
VIF_MAX_COLS = 60

# Maximum points each problem can take off the 0-100 score
WEIGHTS = {"missing": 25, "duplicates": 15, "constant": 15, "skew": 15, "outliers": 10, "risky": 20}


def _is_numeric(s: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)


def _outlier_pct(s: pd.Series) -> float:
    s = s.dropna()
    if s.empty:
        return 0.0
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    iqr = q3 - q1
    if iqr == 0:
        return 0.0
    outside = (s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)
    return float(outside.mean() * 100)


def _vif(df: pd.DataFrame, cols: list[str]) -> dict[str, float]:
    """Variance inflation factor per numeric column (1 / (1 - R^2))."""
    cols = [c for c in cols if df[c].nunique() > 1][:VIF_MAX_COLS]
    if len(cols) < 2:
        return {}
    x = df[cols].dropna()
    if len(x) > VIF_MAX_ROWS:
        x = x.sample(VIF_MAX_ROWS, random_state=0)
    x = x.loc[:, x.std(ddof=0) > 0]
    cols = list(x.columns)
    if len(cols) < 2 or len(x) <= len(cols) + 1:
        return {}
    # The VIFs are the diagonal of the inverse correlation matrix: one small
    # inversion instead of a regression per column. The tiny ridge keeps the
    # inverse defined when columns are exact copies of each other.
    corr = np.corrcoef(x.to_numpy(dtype=float), rowvar=False)
    inverse = np.linalg.inv(corr + 1e-9 * np.eye(len(cols)))
    return {col: float(np.clip(inverse[i, i], 1.0, 1e6)) for i, col in enumerate(cols)}


def _target_corr(df: pd.DataFrame, numeric: list[str], target: str | None) -> dict[str, float]:
    if target is None:
        return {}
    t = df[target]
    if not _is_numeric(t):
        if t.nunique() != 2:
            return {}  # correlation is only meaningful for numeric or binary targets
        codes = pd.Series(pd.factorize(t)[0], index=t.index, dtype=float)
        t = codes.where(codes >= 0)
    cols = [c for c in numeric if c != target]
    if not cols:
        return {}
    r = df[cols].corrwith(t).abs()  # one pass over all columns
    return {col: float(v) for col, v in r.items() if pd.notna(v)}


def _round(value, digits=2):
    if value is None or not math.isfinite(value):
        return None
    return round(float(value), digits)


def analyze(df: pd.DataFrame, target: str | None = None) -> dict:
    rows, cols = df.shape
    if target not in df.columns:
        target = None

    numeric = [c for c in df.columns if _is_numeric(df[c])]
    vifs = _vif(df, [c for c in numeric if c != target])
    corrs = _target_corr(df, numeric, target)

    features, recs = [], []
    n_constant = n_skewed = n_outlier = n_shape_checked = n_risky = 0
    high_vif_cols = {}

    dup_count = int(df.duplicated().sum()) if rows else 0
    if dup_count:
        recs.append(_rec(None, f"{dup_count} duplicate rows", "drop_duplicates",
                         "High" if dup_count / rows > 0.1 else "Medium"))

    for col in df.columns:
        s = df[col]
        present = int(s.notna().sum())
        missing_pct = 100 * (1 - present / rows) if rows else 0.0
        unique = int(s.nunique())
        is_num = col in numeric
        is_target = col == target
        constant = unique <= 1

        skew = outlier_pct = None
        if is_num and unique > MIN_DISTINCT_FOR_SHAPE:
            n_shape_checked += 1
            skew = float(s.skew())
            outlier_pct = _outlier_pct(s)
        skewed = skew is not None and math.isfinite(skew) and abs(skew) > SKEW_LIMIT
        has_outliers = outlier_pct is not None and outlier_pct > OUTLIER_PCT_LIMIT
        non_negative = is_num and present > 0 and float(s.min()) >= 0

        id_like = False
        if not is_target and rows >= 20 and present > 0:
            ratio = unique / present
            if is_num:
                whole = bool((s.dropna() % 1 == 0).all())
                id_like = whole and ratio == 1.0
            else:
                id_like = ratio > ID_UNIQUE_RATIO
        leaks_target = corrs.get(col, 0) > TARGET_CORR_LIMIT
        vif = vifs.get(col)
        high_vif = vif is not None and vif > VIF_LIMIT

        n_constant += constant
        n_risky += id_like or leaks_target or high_vif
        if high_vif:
            high_vif_cols[col] = vif
        n_skewed += skewed
        n_outlier += has_outliers and not skewed

        # --- flags and label -------------------------------------------------
        leakage, risk, cleaning = [], [], []
        if id_like:
            leakage.append("Nearly unique per row (ID-like)")
        if leaks_target:
            leakage.append(f"Correlation with target is {corrs[col]:.2f}")
        if constant:
            risk.append("Constant column (no information)")
        if missing_pct > DROP_MISSING_PCT:
            risk.append(f"{missing_pct:.0f}% missing")
        elif missing_pct > HIGH_MISSING_PCT:
            cleaning.append(f"High missingness ({missing_pct:.0f}%)")
        elif missing_pct > 0:
            cleaning.append(f"{missing_pct:.1f}% missing")
        if high_vif:
            risk.append(f"Multicollinear (VIF {vif:.0f})" if vif < 1000 else "Multicollinear (VIF > 1000)")
        if skewed:
            cleaning.append(f"Skewed (skew {skew:.1f})")
        if has_outliers:
            cleaning.append(f"{outlier_pct:.0f}% outliers")

        if is_target:
            label = "Target"
        elif leakage:
            label = "Leakage-Prone"
        elif risk:
            label = "High Risk"
        elif cleaning:
            label = "Needs Cleaning"
        else:
            label = "Safe"

        features.append({
            "name": col,
            "dtype": str(s.dtype),
            "kind": "numeric" if is_num else "categorical",
            "missing_pct": _round(missing_pct),
            "unique": unique,
            "skew": _round(skew),
            "outlier_pct": _round(outlier_pct),
            "vif": _round(vif),
            "target_corr": _round(corrs.get(col), 3),
            "label": label,
            "reasons": leakage + risk + cleaning,
        })

        # --- one recommendation per feature, most important first ------------
        if is_target:
            if missing_pct > 0:
                recs.append(_rec(col, "Target has missing values", "drop_missing_rows", "High"))
            continue
        if constant:
            recs.append(_rec(col, "Constant column", "drop_feature", "High"))
        elif id_like:
            recs.append(_rec(col, "Looks like an ID", "drop_feature", "High"))
        elif leaks_target:
            recs.append(_rec(col, f"Correlation with target is {corrs[col]:.2f} (possible leakage)",
                             "drop_feature", "High"))
        elif missing_pct > DROP_MISSING_PCT:
            alt = ["median_impute", "mean_impute"] if is_num else ["mode_impute"]
            recs.append(_rec(col, f"{missing_pct:.0f}% missing", "drop_feature", "High", alt))
        elif missing_pct > 0:
            impact = "High" if missing_pct > HIGH_MISSING_PCT else "Medium"
            if is_num:
                first, second = ("median_impute", "mean_impute") if skewed or has_outliers \
                    else ("mean_impute", "median_impute")
                alt = [second, "drop_missing_rows", "drop_feature"]
            else:
                first, alt = "mode_impute", ["drop_missing_rows", "drop_feature"]
            recs.append(_rec(col, f"{missing_pct:.1f}% missing", first, impact, alt))
        elif skewed:
            if non_negative:
                recs.append(_rec(col, f"Skewed distribution (skew {skew:.1f})", "log_transform",
                                 "Medium", ["clip_outliers"]))
            else:
                recs.append(_rec(col, f"Skewed distribution (skew {skew:.1f})", "clip_outliers", "Medium"))
        elif has_outliers:
            recs.append(_rec(col, f"{outlier_pct:.0f}% of values are outliers", "clip_outliers", "Low",
                             ["log_transform"] if non_negative else []))

    # Multicollinearity: suggest dropping one feature of the group, unless a drop
    # that may already resolve it is on the list. Prefer a feature with nothing
    # else to fix, then the highest VIF.
    by_feature = {r["feature"]: r for r in recs}
    if high_vif_cols and not any(by_feature.get(c, {}).get("action") == "drop_feature" for c in high_vif_cols):
        pick = max(high_vif_cols, key=lambda c: (c not in by_feature, high_vif_cols[c]))
        if pick in by_feature:
            recs.remove(by_feature[pick])
        recs.append(_rec(pick, "Nearly duplicates other numeric features (multicollinear)",
                         "drop_feature", "Medium"))

    cells = rows * cols
    metrics = {
        "missing_ratio": float(df.isna().sum().sum() / cells) if cells else 0.0,
        "duplicate_ratio": dup_count / rows if rows else 0.0,
        "constant_ratio": n_constant / cols if cols else 0.0,
        "skewed_ratio": n_skewed / n_shape_checked if n_shape_checked else 0.0,
        "outlier_ratio": n_outlier / n_shape_checked if n_shape_checked else 0.0,
        "risky_ratio": n_risky / cols if cols else 0.0,
    }
    # Missing cells and duplicate rows use a square root so that small amounts
    # still move the score; the column-share metrics are linear.
    penalties = {
        "missing": WEIGHTS["missing"] * math.sqrt(metrics["missing_ratio"]),
        "duplicates": WEIGHTS["duplicates"] * math.sqrt(metrics["duplicate_ratio"]),
        "constant": WEIGHTS["constant"] * metrics["constant_ratio"],
        "skew": WEIGHTS["skew"] * metrics["skewed_ratio"],
        "outliers": WEIGHTS["outliers"] * metrics["outlier_ratio"],
        # ID-like, target-leaking and multicollinear features
        "risky": WEIGHTS["risky"] * metrics["risky_ratio"],
    }
    score = max(0, round(100 - sum(penalties.values())))

    order = {"High": 0, "Medium": 1, "Low": 2}
    recs.sort(key=lambda r: order[r["impact"]])

    labels = {}
    for f in features:
        labels[f["label"]] = labels.get(f["label"], 0) + 1

    return {
        "rows": int(rows),
        "columns": int(cols),
        "target": target,
        "quality_score": score,
        "metrics": {k: round(v, 4) for k, v in metrics.items()},
        "penalties": {k: round(v, 1) for k, v in penalties.items()},
        "label_counts": labels,
        "features": features,
        "recommendations": recs,
    }


def _rec(feature, issue, action, impact, alternatives=()):
    return {
        "feature": feature,
        "issue": issue,
        "action": action,
        "impact": impact,
        "alternatives": list(alternatives),
    }
