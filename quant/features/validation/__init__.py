"""Feature quality validation and automated future-data leakage detection."""
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd


@dataclass
class FeatureQualityReport:
    total_rows: int = 0
    total_features: int = 0
    duplicate_rows: int = 0
    inf_features: list[str] = field(default_factory=list)
    constant_features: list[str] = field(default_factory=list)
    high_null_features: dict[str, float] = field(default_factory=dict)
    outlier_rates: dict[str, float] = field(default_factory=dict)
    passed: bool = True

    def to_dict(self) -> dict:
        return {
            'total_rows': self.total_rows,
            'total_features': self.total_features,
            'duplicate_rows': self.duplicate_rows,
            'inf_features': self.inf_features,
            'constant_features': self.constant_features,
            'high_null_features': self.high_null_features,
            'passed': self.passed,
        }


def validate_feature_matrix(
    df: pd.DataFrame,
    id_cols: tuple[str, ...] = ('symbol', 'timeframe', 'timestamp_utc'),
    max_null_pct: float = 0.35,
) -> FeatureQualityReport:
    present_ids = [c for c in id_cols if c in df.columns]
    feat_cols = [c for c in df.columns if c not in present_ids and c != 'sector' and pd.api.types.is_numeric_dtype(df[c])]
    report = FeatureQualityReport(total_rows=len(df), total_features=len(feat_cols))

    if present_ids:
        report.duplicate_rows = int(df.duplicated(subset=present_ids).sum())

    for col in feat_cols:
        s = df[col].astype(float)
        if np.isinf(s.to_numpy()).any():
            report.inf_features.append(col)
        null_pct = float(s.isna().mean()) if len(s) else 1.0
        if null_pct > max_null_pct:
            report.high_null_features[col] = round(null_pct, 4)
        non_na = s.dropna()
        if len(non_na) > 5 and non_na.nunique() <= 1:
            report.constant_features.append(col)
        if len(non_na) > 20:
            med = float(non_na.median())
            std = float(non_na.std())
            if std > 0:
                report.outlier_rates[col] = round(float((non_na.sub(med).abs() > 5.0 * std).mean()), 4)

    report.passed = (len(report.inf_features) == 0 and report.duplicate_rows == 0)
    return report


def detect_future_leakage(
    df: pd.DataFrame,
    compute_fn: Callable[[pd.DataFrame], pd.DataFrame],
    probe_index: int,
    shock_multiplier: float = 5.0,
    tol: float = 1e-9,
) -> dict:
    """
    Injects a massive price & volume shock strictly AFTER `probe_index` and verifies
    that every computed feature at rows `0..probe_index` is bit-identical (within `tol`).
    """
    base_feats = compute_fn(df.copy())
    shocked = df.copy()
    future_mask = shocked.index > probe_index
    for col in ('open', 'high', 'low', 'close', 'volume'):
        if col in shocked.columns:
            shocked.loc[future_mask, col] = shocked.loc[future_mask, col].astype(float) * shock_multiplier
    shocked_feats = compute_fn(shocked)

    leaked: list[str] = []
    hist_base = base_feats.loc[base_feats.index <= probe_index]
    hist_shock = shocked_feats.loc[shocked_feats.index <= probe_index]

    for col in hist_base.columns:
        if not pd.api.types.is_numeric_dtype(hist_base[col]):
            continue
        a = hist_base[col].to_numpy(dtype=float)
        b = hist_shock[col].to_numpy(dtype=float)
        both_na = np.isnan(a) & np.isnan(b)
        diff = np.abs(a - b)
        mismatch = (~both_na) & ((np.isnan(a) != np.isnan(b)) | (diff > tol))
        if mismatch.any():
            leaked.append(col)

    return {
        'passed': len(leaked) == 0,
        'checked_features': len(hist_base.columns),
        'leaked_features': leaked,
        'probe_index': probe_index,
    }
