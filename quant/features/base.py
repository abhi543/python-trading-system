"""Shared base helpers and safe numeric operations for vectorized feature modules."""
import numpy as np
import pandas as pd


def safe_div(num, den, eps: float = 1e-9):
    """Element-wise division returning NaN where denominator is zero or non-finite."""
    den_arr = np.asarray(den, dtype=float)
    num_arr = np.asarray(num, dtype=float)
    out = np.full(np.broadcast(num_arr, den_arr).shape, np.nan, dtype=float)
    mask = np.isfinite(den_arr) & (np.abs(den_arr) > eps) & np.isfinite(num_arr)
    np.divide(num_arr, den_arr, out=out, where=mask)
    if isinstance(num, pd.Series):
        return pd.Series(out, index=num.index)
    if isinstance(den, pd.Series):
        return pd.Series(out, index=den.index)
    return out


def ensure_sorted_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """Return a clean copy sorted by `timestamp_utc` ascending with float OHLCV columns."""
    out = df.copy()
    if 'timestamp_utc' in out.columns:
        out['timestamp_utc'] = pd.to_datetime(out['timestamp_utc'], utc=True)
        out = out.sort_values('timestamp_utc').reset_index(drop=True)
    for col in ('open', 'high', 'low', 'close', 'volume'):
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors='coerce').astype(float)
    return out


def session_date_ist(ts_series: pd.Series) -> pd.Series:
    """Extract Asia/Kolkata calendar date for session-bounded calculations."""
    ts_utc = pd.to_datetime(ts_series, utc=True)
    return ts_utc.dt.tz_convert('Asia/Kolkata').dt.date


def rolling_linreg_slope_r2(series: pd.Series, window: int) -> tuple[pd.Series, pd.Series]:
    """Vectorized rolling OLS slope and R^2 using backward-looking window only."""
    y = series.astype(float)
    x = np.arange(window, dtype=float)
    x_mean = x.mean()
    x_var = np.sum((x - x_mean) ** 2)

    # Efficient dot product via numpy sliding window view when possible
    vals = y.to_numpy()
    n = len(vals)
    slopes = np.full(n, np.nan, dtype=float)
    r2s = np.full(n, np.nan, dtype=float)
    if n >= window and x_var > 0:
        w = np.lib.stride_tricks.sliding_window_view(vals, window)
        y_mean = np.nanmean(w, axis=1)
        valid = np.all(np.isfinite(w), axis=1)
        xc = x - x_mean
        yc = w - y_mean[:, None]
        cov = np.sum(yc * xc[None, :], axis=1)
        ss_tot = np.sum(yc ** 2, axis=1)
        slope_v = cov / x_var
        ss_reg = (slope_v ** 2) * x_var
        r2_v = np.where(ss_tot > 1e-12, np.clip(ss_reg / np.where(ss_tot > 1e-12, ss_tot, 1.0), 0.0, 1.0), np.nan)
        slopes[window - 1:] = np.where(valid, slope_v, np.nan)
        r2s[window - 1:] = np.where(valid, r2_v, np.nan)
    return pd.Series(slopes, index=series.index), pd.Series(r2s, index=series.index)
