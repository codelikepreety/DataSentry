"""Preprocessing actions. Each returns a new DataFrame and a description."""
import numpy as np
import pandas as pd

LABELS = {
    "drop_feature": "Drop feature",
    "median_impute": "Fill missing with median",
    "mean_impute": "Fill missing with mean",
    "mode_impute": "Fill missing with most common value",
    "drop_missing_rows": "Drop rows where this is missing",
    "log_transform": "Log transform",
    "clip_outliers": "Clip outliers",
    "standard_scale": "Standard scale",
    "drop_duplicates": "Drop duplicate rows",
}


def _numeric(df: pd.DataFrame, feature: str) -> pd.Series:
    s = df[feature]
    if not pd.api.types.is_numeric_dtype(s) or pd.api.types.is_bool_dtype(s):
        raise ValueError(f"'{feature}' is not numeric")
    return s


def apply(df: pd.DataFrame, action: str, feature: str | None) -> tuple[pd.DataFrame, str]:
    if action not in LABELS:
        raise ValueError(f"Unknown action '{action}'")
    df = df.copy()

    if action == "drop_duplicates":
        before = len(df)
        df = df.drop_duplicates().reset_index(drop=True)
        return df, f"Dropped {before - len(df)} duplicate rows"

    if not feature:
        raise ValueError("This action needs a feature")
    if feature not in df.columns:
        raise ValueError(f"Feature '{feature}' not found")

    if action == "drop_feature":
        if df.shape[1] == 1:
            raise ValueError("Cannot drop the only column")
        return df.drop(columns=[feature]), f"Dropped '{feature}'"

    if action == "drop_missing_rows":
        before = len(df)
        df = df.dropna(subset=[feature]).reset_index(drop=True)
        return df, f"Dropped {before - len(df)} rows where '{feature}' was missing"

    if action == "mode_impute":
        modes = df[feature].mode(dropna=True)
        if modes.empty:
            raise ValueError(f"'{feature}' has no values to impute from")
        n = int(df[feature].isna().sum())
        df[feature] = df[feature].fillna(modes.iloc[0])
        return df, f"Filled {n} missing values in '{feature}' with the most common value"

    s = _numeric(df, feature)

    if action in ("median_impute", "mean_impute"):
        if s.notna().sum() == 0:
            raise ValueError(f"'{feature}' has no values to impute from")
        kind = "median" if action == "median_impute" else "mean"
        value = s.median() if kind == "median" else s.mean()
        n = int(s.isna().sum())
        df[feature] = s.fillna(value)
        return df, f"Filled {n} missing values in '{feature}' with the {kind}"

    if action == "log_transform":
        if s.min() < 0:
            raise ValueError(f"'{feature}' has negative values; log transform needs values >= 0")
        df[feature] = np.log1p(s.astype(float))
        return df, f"Applied log(1 + x) to '{feature}'"

    if action == "clip_outliers":
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        n = int(((s < low) | (s > high)).sum())
        df[feature] = s.clip(low, high)
        return df, f"Clipped {n} outliers in '{feature}'"

    # standard_scale
    std = s.std(ddof=0)
    if not std or pd.isna(std):
        raise ValueError(f"'{feature}' is constant and cannot be scaled")
    df[feature] = (s - s.mean()) / std
    return df, f"Standard scaled '{feature}'"
