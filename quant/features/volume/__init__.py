"""Volume analysis features: relative volume, IST session VWAP, money flow, and candle-approx Volume Profile."""
import numpy as np
import pandas as pd

from quant.features.base import safe_div, session_date_ist


def compute_relative_volume(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    v = df['volume'].astype(float)
    for w in (5, 10, 20):
        out[f'vol_sma_{w}'] = v.rolling(w, min_periods=w).mean()
    out['rvol_20'] = safe_div(v, out['vol_sma_20'])
    out['vol_pct_rank_20'] = v.rolling(20, min_periods=10).apply(
        lambda x: np.nan if np.isnan(x[-1]) else float(np.mean(x <= x[-1])), raw=True
    )
    out['vol_accel_5'] = out['vol_sma_5'].pct_change(3).replace([np.inf, -np.inf], np.nan)
    med20 = v.rolling(20, min_periods=10).median()
    out['vol_dev_median_20'] = safe_div(v - med20, med20)
    return out


def compute_session_vwap(df: pd.DataFrame, atr_14: pd.Series | None = None) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    h = df['high'].astype(float)
    l = df['low'].astype(float)
    c = df['close'].astype(float)
    v = df['volume'].astype(float)
    tp = (h + l + c) / 3.0

    if 'timestamp_utc' in df.columns:
        sess = session_date_ist(df['timestamp_utc'])
        cum_pv = (tp * v).groupby(sess).cumsum()
        cum_v = v.groupby(sess).cumsum()
    else:
        cum_pv = (tp * v).cumsum()
        cum_v = v.cumsum()

    vwap = safe_div(cum_pv, cum_v)
    out['session_vwap'] = vwap
    out['vwap_dist'] = safe_div(c - vwap, vwap)
    out['vwap_slope_3'] = vwap.diff(3) / 3.0
    out['vwap_chg_1'] = vwap.pct_change(1).replace([np.inf, -np.inf], np.nan)
    out['above_vwap'] = np.where(vwap.notna(), np.where(c >= vwap, 1.0, 0.0), np.nan)
    if atr_14 is not None:
        out['vwap_dist_atr'] = safe_div(c - vwap, atr_14)
    return out


def compute_money_flow(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    h = df['high'].astype(float)
    l = df['low'].astype(float)
    c = df['close'].astype(float)
    v = df['volume'].astype(float)

    # OBV
    direction = np.sign(c.diff(1).fillna(0.0))
    obv = (direction * v).cumsum()
    out['obv'] = obv
    out['obv_slope_5'] = obv.diff(5) / 5.0

    # Accumulation / Distribution Line & Chaikin Money Flow (20)
    clv = safe_div((c - l) - (h - c), h - l).fillna(0.0)
    mfv = clv * v
    out['ad_line'] = mfv.cumsum()
    out['cmf_20'] = safe_div(mfv.rolling(20, min_periods=10).sum(), v.rolling(20, min_periods=10).sum())

    # Money flow ratio proxy & price-volume correlation
    ret_1 = c.pct_change(1).replace([np.inf, -np.inf], np.nan)
    out['pv_corr_20'] = ret_1.rolling(20, min_periods=10).corr(v)
    out['pv_divergence_proxy'] = np.sign(c.diff(5)) * (-np.sign(obv.diff(5)))
    return out


def compute_volume_profile_approx(df: pd.DataFrame, n_bins: int = 24) -> pd.DataFrame:
    """
    Causal (strictly backward-looking within IST session) candle-based Volume Profile
    approximation. NOT tick-level exchange volume-at-price.
    """
    out = pd.DataFrame(index=df.index)
    n = len(df)
    poc = np.full(n, np.nan)
    vah = np.full(n, np.nan)
    val = np.full(n, np.nan)

    tp = ((df['high'].astype(float) + df['low'].astype(float) + df['close'].astype(float)) / 3.0).to_numpy()
    vol = df['volume'].astype(float).to_numpy()
    sess = session_date_ist(df['timestamp_utc']).to_numpy() if 'timestamp_utc' in df.columns else np.zeros(n, dtype=int)

    start_idx = 0
    for i in range(n):
        if i > 0 and sess[i] != sess[i - 1]:
            start_idx = i
        win_tp = tp[start_idx:i + 1]
        win_v = vol[start_idx:i + 1]
        finite_mask = np.isfinite(win_tp) & np.isfinite(win_v) & (win_v >= 0)
        win_tp = win_tp[finite_mask]
        win_v = win_v[finite_mask]
        tot_v = float(win_v.sum())
        if len(win_tp) < 3 or tot_v <= 0:
            continue
        p_min, p_max = float(win_tp.min()), float(win_tp.max())
        if p_max <= p_min:
            poc[i] = vah[i] = val[i] = p_min
            continue
        hist, edges = np.histogram(win_tp, bins=n_bins, range=(p_min, p_max), weights=win_v)
        centers = 0.5 * (edges[:-1] + edges[1:])
        poc_idx = int(np.argmax(hist))
        poc[i] = centers[poc_idx]

        # Expand 70% value area around POC
        target_v = 0.70 * hist.sum()
        lo = hi = poc_idx
        acc_v = hist[poc_idx]
        while acc_v < target_v and (lo > 0 or hi < n_bins - 1):
            left_v = hist[lo - 1] if lo > 0 else -1.0
            right_v = hist[hi + 1] if hi < n_bins - 1 else -1.0
            if right_v >= left_v and hi < n_bins - 1:
                hi += 1
                acc_v += hist[hi]
            elif lo > 0:
                lo -= 1
                acc_v += hist[lo]
            else:
                break
        val[i] = edges[lo]
        vah[i] = edges[hi + 1]

    c = df['close'].astype(float)
    out['vp_poc'] = poc
    out['vp_vah'] = vah
    out['vp_val'] = val
    out['dist_vp_poc'] = safe_div(c - out['vp_poc'], out['vp_poc'])
    out['dist_vp_vah'] = safe_div(c - out['vp_vah'], out['vp_vah'])
    out['dist_vp_val'] = safe_div(c - out['vp_val'], out['vp_val'])
    out['vp_position'] = np.where(
        out['vp_vah'].notna() & out['vp_val'].notna(),
        np.where(c > out['vp_vah'], 1.0, np.where(c < out['vp_val'], -1.0, 0.0)),
        np.nan,
    )
    return out


def compute_volume_features(df: pd.DataFrame, atr_14: pd.Series | None = None, n_bins: int = 24) -> pd.DataFrame:
    return pd.concat([
        compute_relative_volume(df),
        compute_session_vwap(df, atr_14=atr_14),
        compute_money_flow(df),
        compute_volume_profile_approx(df, n_bins=n_bins),
    ], axis=1)
