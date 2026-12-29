"""Volatility, distribution, autocorrelation, and trailing volatility-regime features."""
import numpy as np
import pandas as pd

from quant.features.base import safe_div


def compute_statistical_features(
    df: pd.DataFrame,
    windows: tuple[int, ...] = (5, 10, 20, 40, 60),
    regime_window: int = 120,
    regime_quantiles: tuple[float, float, float] = (0.25, 0.75, 0.95),
) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    o = df['open'].astype(float)
    h = df['high'].astype(float)
    l = df['low'].astype(float)
    c = df['close'].astype(float)

    ret_1 = c.pct_change(1).replace([np.inf, -np.inf], np.nan)
    log_hl = np.log(safe_div(h, l)).replace([np.inf, -np.inf], np.nan)
    log_co = np.log(safe_div(c, o)).replace([np.inf, -np.inf], np.nan)
    log_ho = np.log(safe_div(h, o)).replace([np.inf, -np.inf], np.nan)
    log_hc = np.log(safe_div(h, c)).replace([np.inf, -np.inf], np.nan)
    log_lo = np.log(safe_div(l, o)).replace([np.inf, -np.inf], np.nan)
    log_lc = np.log(safe_div(l, c)).replace([np.inf, -np.inf], np.nan)

    park_term = (log_hl ** 2) / (4.0 * np.log(2.0))
    gk_term = 0.5 * (log_hl ** 2) - (2.0 * np.log(2.0) - 1.0) * (log_co ** 2)
    rs_term = log_ho * log_hc + log_lo * log_lc

    for w in windows:
        out[f'ret_std_{w}'] = ret_1.rolling(w, min_periods=w).std()
        out[f'ret_var_{w}'] = ret_1.rolling(w, min_periods=w).var()
        out[f'ret_mean_abs_{w}'] = ret_1.abs().rolling(w, min_periods=w).mean()
        out[f'ret_med_abs_{w}'] = ret_1.abs().rolling(w, min_periods=w).median()
        out[f'hl_range_mean_{w}'] = safe_div(h - l, c).rolling(w, min_periods=w).mean()
        out[f'parkinson_vol_{w}'] = np.sqrt(park_term.rolling(w, min_periods=w).mean().clip(lower=0.0))
        out[f'gk_vol_{w}'] = np.sqrt(gk_term.rolling(w, min_periods=w).mean().clip(lower=0.0))
        out[f'rs_vol_{w}'] = np.sqrt(rs_term.rolling(w, min_periods=w).mean().clip(lower=0.0))

    # Distribution & tail features (20-bar)
    out['ret_skew_20'] = ret_1.rolling(20, min_periods=20).skew()
    out['ret_kurt_20'] = ret_1.rolling(20, min_periods=20).kurt()
    q90 = ret_1.rolling(20, min_periods=20).quantile(0.90)
    q10 = ret_1.rolling(20, min_periods=20).quantile(0.10)
    out['ret_qrange_20'] = q90 - q10
    out['ret_max_gain_20'] = ret_1.rolling(20, min_periods=20).max()
    out['ret_max_loss_20'] = ret_1.rolling(20, min_periods=20).min()

    # Rolling 20-bar max drawdown
    roll_peak = c.rolling(20, min_periods=5).max()
    dd = safe_div(c - roll_peak, roll_peak)
    out['max_dd_20'] = dd.rolling(20, min_periods=5).min()

    # Autocorrelation & persistence (strictly backward-looking)
    out['autocorr_1_20'] = ret_1.rolling(20, min_periods=20).corr(ret_1.shift(1))
    out['autocorr_2_20'] = ret_1.rolling(20, min_periods=20).corr(ret_1.shift(2))

    # Volatility acceleration & trailing percentile
    base_vol = out['ret_std_20']
    out['vol_accel_20'] = safe_div(out['ret_std_5'], base_vol)
    out['vol_pct_rank'] = base_vol.rolling(regime_window, min_periods=20).apply(
        lambda x: np.nan if np.isnan(x[-1]) else float(np.mean(x <= x[-1])), raw=True
    )

    # Trailing volatility regime: 0=Low, 1=Normal, 2=High, 3=Extreme
    q_lo, q_hi, q_ext = regime_quantiles
    out['vol_regime'] = np.where(
        out['vol_pct_rank'].isna(),
        np.nan,
        np.where(
            out['vol_pct_rank'] >= q_ext, 3.0,
            np.where(out['vol_pct_rank'] >= q_hi, 2.0,
                     np.where(out['vol_pct_rank'] <= q_lo, 0.0, 1.0)),
        ),
    )
    return out
