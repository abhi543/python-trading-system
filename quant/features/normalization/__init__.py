"""Leakage-safe feature normalization: volatility, rolling historical, robust MAD, and cross-sectional."""
import numpy as np
import pandas as pd

from quant.features.base import safe_div


def apply_volatility_normalization(features_df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=features_df.index)
    atr_pct = features_df['atr_pct_14'] if 'atr_pct_14' in features_df else None
    atr_abs = features_df['atr_14'] if 'atr_14' in features_df else None
    if atr_pct is not None:
        for col in ('ret_1', 'ret_3', 'ret_5', 'ret_10', 'ret_12', 'ret_20'):
            if col in features_df:
                out[f'{col}_atr_norm'] = safe_div(features_df[col], atr_pct)
    if atr_abs is not None and 'close' in features_df:
        for ema_col in ('ema_9', 'ema_20', 'ema_50'):
            if ema_col in features_df:
                out[f'dist_{ema_col}_atr'] = safe_div(features_df['close'] - features_df[ema_col], atr_abs)
    return out


def apply_rolling_zscore_and_mad(features_df: pd.DataFrame, cols: list[str], window: int = 60) -> pd.DataFrame:
    """Strictly backward-looking rolling z-score and robust median/MAD scaling."""
    out = pd.DataFrame(index=features_df.index)
    for col in cols:
        if col not in features_df:
            continue
        s = features_df[col].astype(float)
        mean = s.rolling(window, min_periods=20).mean()
        std = s.rolling(window, min_periods=20).std()
        out[f'{col}_rz_{window}'] = safe_div(s - mean, std).clip(-6.0, 6.0)

        med = s.rolling(window, min_periods=20).median()
        mad = (s - med).abs().rolling(window, min_periods=20).median() * 1.4826
        out[f'{col}_rmad_{window}'] = safe_div(s - med, mad).clip(-6.0, 6.0)
    return out


def apply_cross_sectional_scaling(panel: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Timestamp-aligned robust cross-sectional z-scores across available constituents."""
    out = pd.DataFrame(index=panel.index)
    if 'timestamp_utc' not in panel.columns:
        return out
    grp = panel.groupby('timestamp_utc', sort=False)
    for col in cols:
        if col not in panel:
            continue
        med = grp[col].transform('median')
        abs_dev = (panel[col] - med).abs()
        mad = abs_dev.groupby(panel['timestamp_utc'], sort=False).transform('median') * 1.4826
        out[f'{col}_xs_rz'] = safe_div(panel[col] - med, mad).clip(-6.0, 6.0)
    return out
