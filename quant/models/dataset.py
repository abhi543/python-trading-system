"""
Dataset loader and feature-selection hygiene for Phase 4 shared global models.
Preserves stock symbol and sector identity while excluding IDs, labels,
constants, and excessive-null warm-up columns.
"""
import numpy as np
import pandas as pd

from quant.models.config import CLASS_TO_IDX, NON_FEATURE_COLS


def load_research_dataset(features_path: str, labels_path: str, horizon: str) -> pd.DataFrame:
    """Join features and strictly matching horizon labels on (symbol, timeframe, timestamp_utc)."""
    feat = pd.read_parquet(features_path)
    lbl = pd.read_parquet(labels_path)
    lbl_h = lbl[(lbl['horizon'] == horizon) & (lbl['label_status'] == 'VALID')].copy()
    feat['timestamp_utc'] = pd.to_datetime(feat['timestamp_utc'], utc=True)
    lbl_h['timestamp_utc'] = pd.to_datetime(lbl_h['timestamp_utc'], utc=True)

    merged = feat.merge(
        lbl_h[['symbol', 'timeframe', 'timestamp_utc', 'future_return', 'future_norm_return', 'direction_class', 'neutral_threshold']],
        on=['symbol', 'timeframe', 'timestamp_utc'],
        how='inner',
    )
    merged = merged.sort_values(['timestamp_utc', 'symbol']).reset_index(drop=True)
    merged = merged.drop_duplicates(subset=['symbol', 'timeframe', 'timestamp_utc']).reset_index(drop=True)
    merged['y_class'] = merged['direction_class'].map(CLASS_TO_IDX)
    merged = merged.dropna(subset=['y_class', 'future_return']).reset_index(drop=True)
    merged['y_class'] = merged['y_class'].astype(int)
    return merged


def select_feature_columns(
    train_df: pd.DataFrame,
    max_null_pct: float = 0.25,
) -> tuple[list[str], list[str], dict[str, list[str]]]:
    """
    Select numeric + categorical feature columns strictly using TRAINING split only.
    Returns (selected_numeric_cols, categorical_cols, dropped_reasons).
    """
    dropped: dict[str, list[str]] = {'high_null': [], 'constant': [], 'non_numeric': []}
    selected_num: list[str] = []

    for col in train_df.columns:
        if col in NON_FEATURE_COLS or col == 'y_class':
            continue
        if not pd.api.types.is_numeric_dtype(train_df[col]):
            dropped['non_numeric'].append(col)
            continue
        s = train_df[col].astype(float)
        if float(s.isna().mean()) > max_null_pct:
            dropped['high_null'].append(col)
            continue
        non_na = s.replace([np.inf, -np.inf], np.nan).dropna()
        if len(non_na) < 5 or non_na.nunique() <= 1:
            dropped['constant'].append(col)
            continue
        selected_num.append(col)

    cat_cols = [c for c in ('symbol', 'sector') if c in train_df.columns]
    return selected_num, cat_cols, dropped


def encode_design_matrix(
    df: pd.DataFrame,
    num_cols: list[str],
    cat_cols: list[str],
    cat_categories: dict[str, list[str]] | None = None,
    medians: dict[str, float] | None = None,
) -> tuple[pd.DataFrame, dict[str, list[str]], dict[str, float]]:
    """
    Build clean numeric + integer-coded categorical matrix.
    Imputation medians and category maps MUST be fitted strictly on training data.
    """
    out = df[num_cols].copy()
    out = out.replace([np.inf, -np.inf], np.nan)
    fitted_medians = dict(medians) if medians is not None else {}
    for col in num_cols:
        if col not in fitted_medians:
            val = float(out[col].median()) if out[col].notna().any() else 0.0
            fitted_medians[col] = val if np.isfinite(val) else 0.0
        out[col] = out[col].fillna(fitted_medians[col]).astype(float)

    fitted_cats = dict(cat_categories) if cat_categories is not None else {}
    cat_frames: dict[str, pd.Series] = {}
    for col in cat_cols:
        if col not in fitted_cats:
            fitted_cats[col] = sorted(df[col].astype(str).unique().tolist())
        cat_map = {v: idx for idx, v in enumerate(fitted_cats[col])}
        cat_frames[f'cat_{col}'] = df[col].astype(str).map(cat_map).fillna(-1).astype(int)

    if cat_frames:
        out = pd.concat([out, pd.DataFrame(cat_frames, index=out.index)], axis=1)

    return out, fitted_cats, fitted_medians
