"""
Phase 23 Microstructure Snapshot Runner (50 NSE Nifty stocks, nifty50_v1).

Saves:
- data/models/phase23_microstructure_summary.json
- app/data/phase23_snapshot.json
- app/data/phase23_snapshot_data.py (bundled directly for @vercel/python)
"""
from __future__ import annotations

import json
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from quant.forecasting.targets import normalize_and_dedupe_candles
from quant.microstructure.analyzer import (
    classify_liquidity,
    compute_order_book_imbalance,
    compute_volume_profile,
    estimate_pressure_proxy,
    evaluate_entry_quality,
)
from quant.microstructure.capabilities import assess_provider_capabilities


def run_phase23_microstructure(
    features_path: str | Path = 'data/datasets/nifty50_v1/features.parquet',
    out_summary: str | Path = 'data/models/phase23_microstructure_summary.json',
    out_snapshot_json: str | Path = 'app/data/phase23_snapshot.json',
    out_snapshot_py: str | Path = 'app/data/phase23_snapshot_data.py',
) -> dict[str, Any]:
    t0 = time.perf_counter()
    raw_df = normalize_and_dedupe_candles(pd.read_parquet(features_path))
    last_ts = str(raw_df['timestamp_utc'].max().isoformat())
    n_days = int(raw_df['session_date_ist'].nunique())
    caps = assess_provider_capabilities('YAHOO_FINANCE')
    ob_unavail = compute_order_book_imbalance(None, None)

    stocks: dict[str, Any] = {}
    liq_dist: Counter[str] = Counter()
    eq_dist: Counter[str] = Counter()

    for sym, grp in raw_df.groupby('symbol', sort=True):
        g = grp.sort_values('timestamp_utc').reset_index(drop=True)
        last_session = str(g['session_date_ist'].iloc[-1])
        sess = g[g['session_date_ist'] == last_session]
        last_row = g.iloc[-1]
        close = float(last_row['close'])

        # Real 5m average traded value (INR) across last 20 bars
        tail20 = g.tail(20)
        avg_tv = float((tail20['close'].astype(float) * tail20['volume'].astype(float)).mean())
        rvol = float(last_row['rvol_20']) if 'rvol_20' in g.columns and np.isfinite(last_row['rvol_20']) else None

        # Session VWAP (derived from OHLCV)
        tp = (sess['high'].astype(float) + sess['low'].astype(float) + sess['close'].astype(float)) / 3.0
        sv = np.maximum(0.0, sess['volume'].astype(float))
        vwap = float((tp * sv).sum() / sv.sum()) if sv.sum() > 0 else close
        vwap_dist_pct = ((close - vwap) / vwap * 100.0) if vwap > 0 else 0.0

        liq = classify_liquidity(avg_traded_value_inr=avg_tv, rvol=rvol, order_value_inr=5000.0)
        vp = compute_volume_profile(sess, bins=16)
        press = estimate_pressure_proxy(sess)
        eq = evaluate_entry_quality(liquidity=liq, vwap_dist_pct=vwap_dist_pct, rvol=rvol, order_book=ob_unavail)

        stocks[str(sym)] = {
            'symbol': str(sym),
            'last_price': round(close, 2),
            'session_vwap': round(vwap, 2),
            'vwap_dist_pct': round(vwap_dist_pct, 3),
            'rvol_20': round(rvol, 2) if rvol is not None else None,
            'liquidity': liq,
            'volume_profile': vp,
            'pressure_proxy': press,
            'order_book': ob_unavail,
            'entry_quality': eq,
            'bid_ask_spread': {'status': 'UNAVAILABLE', 'value': None},
        }
        liq_dist[liq['classification']] += 1
        eq_dist[eq['outcome']] += 1

    elapsed = round(time.perf_counter() - t0, 2)
    payload: dict[str, Any] = {
        'phase': 23,
        'generated_at_utc': datetime.now(timezone.utc).isoformat(),
        'last_data_timestamp_utc': last_ts,
        'trading_days': n_days,
        'symbols_count': len(stocks),
        'elapsed_sec': elapsed,
        'capabilities': caps,
        'liquidity_distribution': dict(liq_dist),
        'entry_quality_distribution': dict(eq_dist),
        'stocks': stocks,
    }

    Path(out_summary).parent.mkdir(parents=True, exist_ok=True)
    Path(out_summary).write_text(json.dumps(payload, indent=2), encoding='utf-8')
    compact = json.dumps(payload, separators=(',', ':'))
    Path(out_snapshot_json).parent.mkdir(parents=True, exist_ok=True)
    Path(out_snapshot_json).write_text(compact, encoding='utf-8')
    header = '# Auto-generated Phase 23 read-only snapshot for reliable Vercel serverless bundling.\n'
    Path(out_snapshot_py).write_text(header + 'SNAPSHOT_JSON = ' + repr(compact) + '\n', encoding='utf-8')
    return payload


if __name__ == '__main__':
    r = run_phase23_microstructure()
    print(f"Phase 23 completed in {r['elapsed_sec']}s | symbols={r['symbols_count']}")
    print("  Liquidity dist:", r['liquidity_distribution'])
    print("  Entry quality dist:", r['entry_quality_distribution'])
