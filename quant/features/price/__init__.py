"""Price action features: returns, moving averages, structure, momentum, and trend."""
import numpy as np
import pandas as pd

from quant.features.base import rolling_linreg_slope_r2, safe_div, session_date_ist


def compute_returns(df: pd.DataFrame, periods: tuple[int, ...] = (1, 2, 3, 5, 10, 12, 20, 40)) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    close = df['close'].astype(float)
    open_ = df['open'].astype(float)

    for p in periods:
        r = close.pct_change(p).replace([np.inf, -np.inf], np.nan)
        out[f'ret_{p}'] = r
        out[f'log_ret_{p}'] = np.log(safe_div(close, close.shift(p))).replace([np.inf, -np.inf], np.nan)
        out[f'pct_ret_{p}'] = r * 100.0

    # Cumulative session return & return relative to previous session close (IST bounded)
    if 'timestamp_utc' in df.columns:
        sess = session_date_ist(df['timestamp_utc'])
        sess_open = open_.groupby(sess).transform('first')
        out['cum_session_ret'] = safe_div(close - sess_open, sess_open)
        prev_sess_close = close.groupby(sess).last().shift(1)
        mapped_prev = sess.map(prev_sess_close)
        out['ret_prev_close'] = safe_div(close - mapped_prev, mapped_prev)
    else:
        out['cum_session_ret'] = safe_div(close - open_.iloc[0], open_.iloc[0]) if len(df) else np.nan
        out['ret_prev_close'] = np.nan

    return out


def compute_moving_averages(
    df: pd.DataFrame,
    sma_windows: tuple[int, ...] = (5, 10, 20, 50, 100, 200),
    ema_windows: tuple[int, ...] = (5, 9, 10, 20, 30, 50, 100, 200),
) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    close = df['close'].astype(float)

    for w in sma_windows:
        sma = close.rolling(w, min_periods=w).mean()
        out[f'sma_{w}'] = sma
        out[f'dist_sma_{w}'] = safe_div(close - sma, sma)
        out[f'sma_{w}_slope'] = sma.pct_change(3).replace([np.inf, -np.inf], np.nan)

    for w in ema_windows:
        ema = close.ewm(span=w, adjust=False, min_periods=w).mean()
        out[f'ema_{w}'] = ema
        out[f'dist_ema_{w}'] = safe_div(close - ema, ema)
        out[f'ema_{w}_slope'] = ema.pct_change(3).replace([np.inf, -np.inf], np.nan)

    # Key EMA spreads & crossover states
    for fast, slow in ((9, 20), (20, 50), (50, 200)):
        if f'ema_{fast}' in out and f'ema_{slow}' in out:
            out[f'ema_{fast}_{slow}_spread'] = safe_div(out[f'ema_{fast}'] - out[f'ema_{slow}'], out[f'ema_{slow}'])
            out[f'ema_{fast}_{slow}_cross'] = np.where(
                out[f'ema_{fast}'].notna() & out[f'ema_{slow}'].notna(),
                np.where(out[f'ema_{fast}'] > out[f'ema_{slow}'], 1.0, -1.0),
                np.nan,
            )
    return out


def compute_price_structure(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    o = df['open'].astype(float)
    h = df['high'].astype(float)
    l = df['low'].astype(float)
    c = df['close'].astype(float)
    rng = (h - l).replace(0.0, np.nan)

    # Candle anatomy
    out['candle_body_pct'] = safe_div((c - o).abs(), rng)
    out['upper_wick_pct'] = safe_div(h - np.maximum(o, c), rng)
    out['lower_wick_pct'] = safe_div(np.minimum(o, c) - l, rng)
    out['close_location'] = safe_div(c - l, rng)

    # Range expansion / contraction
    avg_rng_10 = (h - l).rolling(10, min_periods=5).mean()
    out['range_expansion'] = safe_div(h - l, avg_rng_10)
    out['range_contraction'] = (out['range_expansion'] < 0.7).astype(float)

    # Rolling 20 / 50 high & low proxy distances
    for w in (20, 50):
        rh = h.rolling(w, min_periods=w).max()
        rl = l.rolling(w, min_periods=w).min()
        out[f'dist_roll_high_{w}'] = safe_div(c - rh, rh)
        out[f'dist_roll_low_{w}'] = safe_div(c - rl, rl)

    # Session & previous-day structure (strictly backward-looking)
    if 'timestamp_utc' in df.columns:
        sess = session_date_ist(df['timestamp_utc'])
        s_high = h.groupby(sess).cummax()
        s_low = l.groupby(sess).cummin()
        out['dist_session_high'] = safe_div(c - s_high, s_high)
        out['dist_session_low'] = safe_div(c - s_low, s_low)

        pdh = sess.map(h.groupby(sess).max().shift(1))
        pdl = sess.map(l.groupby(sess).min().shift(1))
        pdc = sess.map(c.groupby(sess).last().shift(1))
        out['dist_prev_day_high'] = safe_div(c - pdh, pdh)
        out['dist_prev_day_low'] = safe_div(c - pdl, pdl)
        out['dist_prev_day_close'] = safe_div(c - pdc, pdc)
    else:
        out['dist_session_high'] = np.nan
        out['dist_session_low'] = np.nan
        out['dist_prev_day_high'] = np.nan
        out['dist_prev_day_low'] = np.nan
        out['dist_prev_day_close'] = np.nan

    return out


def compute_trend_features(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    h = df['high'].astype(float)
    l = df['low'].astype(float)
    c = df['close'].astype(float)
    o = df['open'].astype(float)

    hh = (h > h.shift(1)).astype(float)
    ll = (l < l.shift(1)).astype(float)
    hc = (c > c.shift(1)).astype(float)
    lc = (c < c.shift(1)).astype(float)

    out['hh_freq_10'] = hh.rolling(10, min_periods=5).mean()
    out['ll_freq_10'] = ll.rolling(10, min_periods=5).mean()
    out['hc_freq_10'] = hc.rolling(10, min_periods=5).mean()
    out['lc_freq_10'] = lc.rolling(10, min_periods=5).mean()
    out['trend_persistence_10'] = out['hc_freq_10'] - out['lc_freq_10']
    out['directional_consistency_10'] = (c.diff(1).abs().rolling(10, min_periods=5).sum()).pipe(
        lambda denom: safe_div((c - c.shift(10)).abs(), denom)
    )

    # Consecutive up/down candles (vectorized streak count)
    pos = (c > o).to_numpy()
    neg = (c < o).to_numpy()
    pos_streak = np.zeros(len(df), dtype=float)
    neg_streak = np.zeros(len(df), dtype=float)
    for i in range(len(df)):
        if pos[i]:
            pos_streak[i] = (pos_streak[i - 1] + 1.0) if i > 0 else 1.0
        if neg[i]:
            neg_streak[i] = (neg_streak[i - 1] + 1.0) if i > 0 else 1.0
    out['consec_pos'] = pos_streak
    out['consec_neg'] = neg_streak

    slope20, r2_20 = rolling_linreg_slope_r2(c, 20)
    out['reg_slope_20'] = safe_div(slope20, c)
    out['reg_r2_20'] = r2_20
    out['trend_accel_20'] = out['reg_slope_20'].diff(5)
    return out


def compute_price_features(df: pd.DataFrame) -> pd.DataFrame:
    return pd.concat([
        compute_returns(df),
        compute_moving_averages(df),
        compute_price_structure(df),
        compute_trend_features(df),
    ], axis=1)
