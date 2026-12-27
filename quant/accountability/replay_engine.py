"""
Leakage-Safe Historical Replay Engine (Phase 6).
Reconstructs predictions at historical timestamps using strictly point-in-time data.
Always marks outputs as `record_type='HISTORICAL_REPLAY'` — NEVER as original live predictions.
"""
from typing import Any
import pandas as pd

from quant.intelligence.regime_detector import MarketRegimeDetector


def replay_timestamp_slice(
    features_df: pd.DataFrame,
    target_ts_utc: pd.Timestamp,
    model_version: str = 'phase4-v1',
) -> dict[str, Any]:
    """Select strictly completed features with timestamp_utc == target_ts_utc (zero future rows)."""
    ts = pd.to_datetime(target_ts_utc, utc=True)
    all_ts = pd.to_datetime(features_df['timestamp_utc'], utc=True)
    # Strict causal mask: only rows <= target timestamp are visible
    visible = features_df[all_ts <= ts]
    if visible.empty:
        return {'status': 'NO_DATA', 'record_type': 'HISTORICAL_REPLAY', 'rows': 0}

    snap = visible[all_ts.loc[visible.index] == ts].copy()
    if snap.empty:
        latest_avail = visible['timestamp_utc'].max()
        snap = visible[visible['timestamp_utc'] == latest_avail].copy()

    regime = MarketRegimeDetector().detect_from_snapshot(snap)
    return {
        'status': 'REPLAYED',
        'record_type': 'HISTORICAL_REPLAY',
        'requested_ts_utc': ts.isoformat(),
        'snapshot_ts_utc': pd.to_datetime(snap['timestamp_utc'].max(), utc=True).isoformat(),
        'model_version': model_version,
        'symbols_count': int(snap['symbol'].nunique()),
        'regime': regime,
        'rows': int(len(snap)),
    }
