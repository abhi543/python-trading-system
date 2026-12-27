"""
Trading-session-aware target builder for Phase 14 (Asia/Kolkata).

Ensures:
- Forward horizons (30M=6, 1H=12, 2H=24, 3H=36 5m bars) NEVER cross overnight session boundaries.
- Duplicate (symbol, timestamp_utc) rows are removed deterministically.
- Rows without a complete in-session future bar are marked INVALID_OVERNIGHT_OR_INCOMPLETE.
"""
import numpy as np
import pandas as pd

from quant.forecasting.config import HORIZON_BARS, IDX_TO_DIRECTION

IST_TZ = 'Asia/Kolkata'


def normalize_and_dedupe_candles(df: pd.DataFrame) -> pd.DataFrame:
    """Sort by (symbol, timestamp_utc), drop duplicates, and attach IST session date."""
    out = df.copy()
    out['timestamp_utc'] = pd.to_datetime(out['timestamp_utc'], utc=True)
    out = out.drop_duplicates(subset=['symbol', 'timestamp_utc'], keep='last')
    out = out.sort_values(['symbol', 'timestamp_utc']).reset_index(drop=True)
    out['session_date_ist'] = out['timestamp_utc'].dt.tz_convert(IST_TZ).dt.date.astype(str)
    return out


def build_session_aware_horizon_targets(
    features_df: pd.DataFrame,
    horizon: str,
    neutral_threshold: float,
) -> pd.DataFrame:
    """
    Attach in-session forward return and 3-class direction targets for one horizon.

    Strict rule: future bar at `shift(-k)` must belong to the SAME symbol AND the
    SAME Asia/Kolkata trading session date. Overnight gaps are never mixed into
    intraday labels.
    """
    h = horizon.upper()
    if h not in HORIZON_BARS:
        raise ValueError(f'Unsupported horizon: {horizon}. Expected one of {list(HORIZON_BARS)}')
    bars = HORIZON_BARS[h]

    df = normalize_and_dedupe_candles(features_df)
    grp = df.groupby('symbol', sort=False)
    future_close = grp['close'].shift(-bars)
    future_session = grp['session_date_ist'].shift(-bars)

    same_session = future_session == df['session_date_ist']
    valid = same_session & future_close.notna() & df['close'].notna() & (df['close'] > 0)

    df['future_close'] = np.where(valid, future_close, np.nan)
    df['future_return'] = np.where(valid, (future_close - df['close']) / df['close'], np.nan)

    direction_idx = np.full(len(df), -1, dtype=int)
    ret = df['future_return'].to_numpy(dtype=float)
    valid_arr = valid.to_numpy(dtype=bool)
    direction_idx[valid_arr & (ret > neutral_threshold)] = 2   # BULLISH
    direction_idx[valid_arr & (ret < -neutral_threshold)] = 0  # BEARISH
    direction_idx[valid_arr & (np.abs(ret) <= neutral_threshold)] = 1  # NEUTRAL

    df['direction_idx'] = direction_idx
    df['direction'] = [IDX_TO_DIRECTION.get(i, 'INVALID') for i in direction_idx]
    df['target_status'] = np.where(valid_arr, 'VALID', 'INCOMPLETE_OR_OVERNIGHT')
    df['horizon'] = h
    df['horizon_bars'] = bars
    return df
