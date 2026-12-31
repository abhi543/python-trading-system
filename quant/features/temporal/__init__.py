"""Temporal / IST session features and strictly completed-bar multi-timeframe joins."""
import numpy as np
import pandas as pd

from quant.features.base import safe_div


def compute_temporal_features(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    ts_utc = pd.to_datetime(df['timestamp_utc'], utc=True)
    ts_ist = ts_utc.dt.tz_convert('Asia/Kolkata')

    minutes_since_midnight = ts_ist.dt.hour * 60 + ts_ist.dt.minute
    sess_min = (minutes_since_midnight - (9 * 60 + 15)).clip(lower=0, upper=375)
    out['session_minute'] = sess_min.astype(float)
    out['session_progress'] = sess_min.astype(float) / 375.0
    out['time_to_close_min'] = (375.0 - sess_min.astype(float)).clip(lower=0.0)
    out['is_opening_session'] = (sess_min < 30).astype(float)
    out['is_morning_session'] = ((sess_min >= 30) & (sess_min < 120)).astype(float)
    out['is_midday_session'] = ((sess_min >= 120) & (sess_min < 315)).astype(float)
    out['is_closing_session'] = (sess_min >= 315).astype(float)
    out['day_of_week'] = ts_ist.dt.day_of_week.astype(float)
    out['month'] = ts_ist.dt.month.astype(float)

    # Opening range (first 15 min = first 3 x 5m bars) — backward-looking via expanding after 3 bars
    if {'open', 'high', 'low', 'close'}.issubset(df.columns):
        sess = ts_ist.dt.date
        o = df['open'].astype(float)
        h = df['high'].astype(float)
        l = df['low'].astype(float)
        c = df['close'].astype(float)
        s_open = o.groupby(sess).transform('first')
        prev_close = sess.map(c.groupby(sess).last().shift(1))
        out['gap_from_prev_close'] = safe_div(s_open - prev_close, prev_close)
        out['intraday_ret_from_open'] = safe_div(c - s_open, s_open)
        s_high = h.groupby(sess).cummax()
        s_low = l.groupby(sess).cummin()
        out['intraday_hl_range_pct'] = safe_div(s_high - s_low, s_open)
    return out


def align_higher_timeframe_completed_only(
    base_df: pd.DataFrame,
    htf_df: pd.DataFrame,
    htf_duration_seconds: int,
    prefix: str,
    columns: list[str],
) -> pd.DataFrame:
    """
    Strictly anti-lookahead `merge_asof` join.
    A higher-timeframe bar starting at `htf_ts` only becomes available at
    `available_at = htf_ts + htf_duration_seconds`.
    Base row at `base_ts` receives ONLY the most recent HTF bar with `available_at <= base_ts`.
    """
    b = base_df[['timestamp_utc']].copy()
    b['timestamp_utc'] = pd.to_datetime(b['timestamp_utc'], utc=True)
    b['_orig_idx'] = base_df.index

    h = htf_df[['timestamp_utc'] + columns].copy()
    h['timestamp_utc'] = pd.to_datetime(h['timestamp_utc'], utc=True)
    h['available_at_utc'] = h['timestamp_utc'] + pd.to_timedelta(htf_duration_seconds, unit='s')
    h = h.sort_values('available_at_utc')

    rename_map = {col: f'{prefix}_{col}' for col in columns}
    h = h.rename(columns=rename_map)

    merged = pd.merge_asof(
        b.sort_values('timestamp_utc'),
        h[['available_at_utc'] + list(rename_map.values())],
        left_on='timestamp_utc',
        right_on='available_at_utc',
        direction='backward',
    )
    merged = merged.set_index('_orig_idx').reindex(base_df.index)
    return merged[list(rename_map.values())]
