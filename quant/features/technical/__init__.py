"""Technical indicator features (RSI, MACD, Stochastic, ADX, Bollinger, ATR, CCI, Williams %R, ROC, MFI)."""
import numpy as np
import pandas as pd

from quant.features.base import safe_div


def _wilder_smooth(series: pd.Series, period: int) -> pd.Series:
    return series.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()


def compute_rsi(df: pd.DataFrame, periods: tuple[int, ...] = (7, 14, 21)) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    delta = df['close'].astype(float).diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta.clip(upper=0.0))

    for p in periods:
        avg_g = _wilder_smooth(gain, p)
        avg_l = _wilder_smooth(loss, p)
        rs = safe_div(avg_g, avg_l)
        rsi = 100.0 - (100.0 / (1.0 + rs))
        # Handle pure-gain windows where avg_l == 0 and avg_g > 0
        rsi = rsi.where(~((avg_l == 0) & (avg_g > 0)), 100.0)
        rsi = rsi.where(~((avg_l == 0) & (avg_g == 0)), 50.0)
        out[f'rsi_{p}'] = rsi
        out[f'rsi_{p}_chg'] = rsi.diff(1)
        out[f'rsi_{p}_slope'] = rsi.diff(3) / 3.0
        out[f'rsi_{p}_dist_50'] = rsi - 50.0
        out[f'rsi_{p}_state'] = np.where(rsi >= 70.0, 1.0, np.where(rsi <= 30.0, -1.0, 0.0))
    return out


def compute_macd(df: pd.DataFrame, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    close = df['close'].astype(float)
    ema_f = close.ewm(span=fast, adjust=False, min_periods=fast).mean()
    ema_s = close.ewm(span=slow, adjust=False, min_periods=slow).mean()
    macd = ema_f - ema_s
    sig = macd.ewm(span=signal, adjust=False, min_periods=signal).mean()
    hist = macd - sig
    out['macd'] = macd
    out['macd_signal'] = sig
    out['macd_hist'] = hist
    out['macd_hist_chg'] = hist.diff(1)
    out['macd_hist_slope'] = hist.diff(3) / 3.0
    out['macd_zero_pos'] = np.where(macd.notna(), np.where(macd >= 0.0, 1.0, -1.0), np.nan)
    out['macd_cross_state'] = np.where(macd.notna() & sig.notna(), np.where(macd >= sig, 1.0, -1.0), np.nan)
    return out


def compute_stochastic(df: pd.DataFrame, k_period: int = 14, d_period: int = 3) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    h = df['high'].astype(float)
    l = df['low'].astype(float)
    c = df['close'].astype(float)
    hh = h.rolling(k_period, min_periods=k_period).max()
    ll = l.rolling(k_period, min_periods=k_period).min()
    k = safe_div(c - ll, hh - ll) * 100.0
    d = k.rolling(d_period, min_periods=d_period).mean()
    out['stoch_k'] = k
    out['stoch_d'] = d
    out['stoch_cross'] = np.where(k.notna() & d.notna(), np.where(k >= d, 1.0, -1.0), np.nan)
    out['stoch_dist_mid'] = k - 50.0
    return out


def compute_atr(df: pd.DataFrame, periods: tuple[int, ...] = (7, 14, 21)) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    h = df['high'].astype(float)
    l = df['low'].astype(float)
    c = df['close'].astype(float)
    prev_c = c.shift(1)
    tr = pd.concat([h - l, (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1)
    for p in periods:
        atr = _wilder_smooth(tr, p)
        out[f'atr_{p}'] = atr
        out[f'atr_pct_{p}'] = safe_div(atr, c)
    out['atr_norm_ret_1'] = safe_div(c.diff(1), out['atr_14'])
    out['atr_vol_expansion'] = safe_div(out['atr_7'], out['atr_21'])
    return out


def compute_adx(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    h = df['high'].astype(float)
    l = df['low'].astype(float)
    c = df['close'].astype(float)
    up_move = h.diff(1)
    down_move = -l.diff(1)
    plus_dm = pd.Series(np.where((up_move > down_move) & (up_move > 0), up_move, 0.0), index=df.index)
    minus_dm = pd.Series(np.where((down_move > up_move) & (down_move > 0), down_move, 0.0), index=df.index)
    prev_c = c.shift(1)
    tr = pd.concat([h - l, (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1)
    atr = _wilder_smooth(tr, period)
    plus_di = 100.0 * safe_div(_wilder_smooth(plus_dm, period), atr)
    minus_di = 100.0 * safe_div(_wilder_smooth(minus_dm, period), atr)
    dx = 100.0 * safe_div((plus_di - minus_di).abs(), plus_di + minus_di)
    adx = _wilder_smooth(dx, period)
    out['adx_14'] = adx
    out['plus_di_14'] = plus_di
    out['minus_di_14'] = minus_di
    out['di_spread_14'] = plus_di - minus_di
    out['adx_14_chg'] = adx.diff(1)
    return out


def compute_bollinger(df: pd.DataFrame, window: int = 20, num_std: float = 2.0) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    c = df['close'].astype(float)
    mid = c.rolling(window, min_periods=window).mean()
    std = c.rolling(window, min_periods=window).std(ddof=0)
    upper = mid + num_std * std
    lower = mid - num_std * std
    out['bb_upper'] = upper
    out['bb_middle'] = mid
    out['bb_lower'] = lower
    out['bb_bandwidth'] = safe_div(upper - lower, mid)
    out['bb_pct_b'] = safe_div(c - lower, upper - lower)
    out['bb_dist_upper'] = safe_div(c - upper, upper)
    out['bb_dist_lower'] = safe_div(c - lower, lower)
    out['bb_bw_chg'] = out['bb_bandwidth'].diff(3)
    return out


def compute_additional_oscillators(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    h = df['high'].astype(float)
    l = df['low'].astype(float)
    c = df['close'].astype(float)
    v = df['volume'].astype(float)
    tp = (h + l + c) / 3.0

    # CCI 20
    tp_sma = tp.rolling(20, min_periods=20).mean()
    tp_mad = tp.rolling(20, min_periods=20).apply(lambda x: np.mean(np.abs(x - np.mean(x))), raw=True)
    out['cci_20'] = safe_div(tp - tp_sma, 0.015 * tp_mad)

    # Williams %R 14
    hh14 = h.rolling(14, min_periods=14).max()
    ll14 = l.rolling(14, min_periods=14).min()
    out['williams_r_14'] = safe_div(hh14 - c, hh14 - ll14) * -100.0

    # ROC 10
    out['roc_10'] = safe_div(c - c.shift(10), c.shift(10)) * 100.0

    # MFI 14
    rmf = tp * v
    tp_diff = tp.diff(1)
    pos_mf = pd.Series(np.where(tp_diff > 0, rmf, 0.0), index=df.index).rolling(14, min_periods=14).sum()
    neg_mf = pd.Series(np.where(tp_diff < 0, rmf, 0.0), index=df.index).rolling(14, min_periods=14).sum()
    mfr = safe_div(pos_mf, neg_mf)
    mfi = 100.0 - (100.0 / (1.0 + mfr))
    mfi = mfi.where(~((neg_mf == 0) & (pos_mf > 0)), 100.0)
    out['mfi_14'] = mfi
    return out


def compute_technical_features(df: pd.DataFrame) -> pd.DataFrame:
    return pd.concat([
        compute_rsi(df),
        compute_macd(df),
        compute_stochastic(df),
        compute_atr(df),
        compute_adx(df),
        compute_bollinger(df),
        compute_additional_oscillators(df),
    ], axis=1)
