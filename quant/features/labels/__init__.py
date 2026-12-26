"""
Training label generator — strictly separated from feature matrices!
Primary intraday horizons on 5m bars:
- 1h = 12 completed bars within the SAME IST trading session
- 2h = 24 completed bars within the SAME IST trading session
- 3h = 36 completed bars within the SAME IST trading session

Never bridges missing intraday bars across overnight session boundaries.
"""
import numpy as np
import pandas as pd

from quant.features.base import safe_div, session_date_ist
from quant.features.config import LABEL_VERSION


def generate_intraday_labels(
    df: pd.DataFrame,
    horizons: dict[str, int] | None = None,
    neutral_atr_mult: float = 0.5,
    label_version: str = LABEL_VERSION,
) -> pd.DataFrame:
    horizons = horizons or {'1h': 12, '2h': 24, '3h': 36}
    close = df['close'].astype(float)
    sess = session_date_ist(df['timestamp_utc']) if 'timestamp_utc' in df.columns else pd.Series(0, index=df.index)

    # Trailing volatility scale (ATR-14 % approx) computed strictly backward-looking
    prev_c = close.shift(1)
    tr = pd.concat([
        df['high'].astype(float) - df['low'].astype(float),
        (df['high'].astype(float) - prev_c).abs(),
        (df['low'].astype(float) - prev_c).abs(),
    ], axis=1).max(axis=1)
    atr14_pct = safe_div(tr.ewm(alpha=1.0 / 14.0, adjust=False, min_periods=14).mean(), close)
    ret_1 = close.pct_change(1)

    records = []
    for h_name, bars in horizons.items():
        # Shift within each IST session so overnight gaps NEVER leak into intraday labels
        fwd_close = close.groupby(sess).shift(-bars)
        fwd_ret = safe_div(fwd_close - close, close)
        fwd_vol = ret_1.groupby(sess).transform(
            lambda s: s.rolling(bars, min_periods=bars).std().shift(-bars)
        )
        # Volatility-aware neutral threshold scaled by sqrt(bars / 12)
        thresh = (atr14_pct * neutral_atr_mult * np.sqrt(bars / 12.0)).clip(lower=0.0015, upper=0.03)
        norm_ret = safe_div(fwd_ret, thresh)

        direction = pd.Series(index=df.index, dtype='object')
        valid = fwd_ret.notna() & thresh.notna()
        direction[valid & (fwd_ret > thresh)] = 'UP'
        direction[valid & (fwd_ret < -thresh)] = 'DOWN'
        direction[valid & (fwd_ret.abs() <= thresh)] = 'NEUTRAL'
        direction[~valid] = None

        # Trailing empirical Q10/Q50/Q90 research benchmarks (NOT future-fitted!)
        tmp = pd.DataFrame({
            'symbol': df['symbol'] if 'symbol' in df.columns else 'UNKNOWN',
            'timeframe': df['timeframe'] if 'timeframe' in df.columns else '5m',
            'timestamp_utc': df['timestamp_utc'] if 'timestamp_utc' in df.columns else None,
            'horizon': h_name,
            'horizon_bars': bars,
            'future_return': fwd_ret,
            'future_norm_return': norm_ret,
            'future_realized_vol': fwd_vol,
            'neutral_threshold': thresh,
            'direction_class': direction,
            'label_status': np.where(valid, 'VALID', 'INCOMPLETE_HORIZON'),
            'label_version': label_version,
        })
        records.append(tmp)

    return pd.concat(records, ignore_index=True)
