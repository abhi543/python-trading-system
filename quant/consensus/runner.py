"""
Phase 16 Consensus Runner — fuses Phase 14 + Phase 15 + Phase 3 features across all 50 stocks.

Saves:
- data/models/phase16_consensus_summary.json
- app/data/phase16_snapshot.json
- app/data/phase16_snapshot_data.py (bundled directly for @vercel/python)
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

from quant.consensus.adapters import (
    adapt_ai_forecast,
    adapt_market_breadth,
    adapt_market_regime,
    adapt_sector,
    adapt_technical,
    adapt_volume,
)
from quant.consensus.correlation import BASE_WEIGHTS, GROUP_MAX_WEIGHT, SOURCE_GROUPS, compute_pairwise_correlation
from quant.consensus.engine import CONSENSUS_VERSION, evaluate_stock_horizon_consensus
from quant.consensus.schema import DIR_TO_SIGN
from quant.forecasting.targets import normalize_and_dedupe_candles

HORIZONS = ('30M', '1H', '2H', '3H')


def run_phase16_consensus(
    features_path: str | Path = 'data/datasets/nifty50_v1/features.parquet',
    p14_path: str | Path = 'app/data/phase14_snapshot.json',
    p15_path: str | Path = 'app/data/phase15_snapshot.json',
    out_summary: str | Path = 'data/models/phase16_consensus_summary.json',
    out_snapshot_json: str | Path = 'app/data/phase16_snapshot.json',
    out_snapshot_py: str | Path = 'app/data/phase16_snapshot_data.py',
) -> dict[str, Any]:
    t0 = time.perf_counter()
    now_iso = datetime.now(timezone.utc).isoformat()

    p14 = json.loads(Path(p14_path).read_text(encoding='utf-8')) if Path(p14_path).exists() else {}
    p15 = json.loads(Path(p15_path).read_text(encoding='utf-8')) if Path(p15_path).exists() else {}
    p14_fc = p14.get('forecasts') or {}
    p15_stocks = p15.get('stocks') or {}
    trading_days = int(p14.get('trading_days') or p15.get('trading_days') or 5)
    last_ts = p14.get('last_data_timestamp_utc') or p15.get('last_data_timestamp_utc')

    raw_df = normalize_and_dedupe_candles(pd.read_parquet(features_path))
    latest_rows = (
        raw_df.sort_values(['symbol', 'timestamp_utc'])
        .groupby('symbol', as_index=False)
        .tail(1)
        .reset_index(drop=True)
    )
    row_by_sym = {str(r['symbol']): r.to_dict() for _, r in latest_rows.iterrows()}

    # Universe breadth & market ret_5 proxy at latest bar
    ret1_vals = [float(r['ret_1']) for r in row_by_sym.values() if 'ret_1' in r and np.isfinite(r['ret_1'])]
    ret5_vals = [float(r['ret_5']) for r in row_by_sym.values() if 'ret_5' in r and np.isfinite(r['ret_5'])]
    breadth_pct_pos = float(np.mean([v > 0 for v in ret1_vals])) if ret1_vals else None
    market_ret5 = float(np.median(ret5_vals)) if ret5_vals else 0.0

    # Derive simple honest reliability priors from Phase 14 (no inflated numbers)
    p14_horizons = p14.get('horizons') or {}
    ai_rel_by_h: dict[str, float] = {}
    for h in HORIZONS:
        info = p14_horizons.get(h) or {}
        ai_rel_by_h[h] = 0.52 if info.get('selected_beats_baseline') else 0.42

    universe_results: dict[str, dict[str, Any]] = {}
    decision_dist_by_h: dict[str, dict[str, int]] = {h: {} for h in HORIZONS}
    corr_matrix_inputs: dict[str, list[float]] = {
        s: [] for s in ('AI_FORECAST', 'TECHNICAL', 'MARKET_REGIME', 'VOLUME', 'SECTOR', 'MARKET_BREADTH')
    }

    for sym in sorted(row_by_sym.keys()):
        row = row_by_sym[sym]
        ts = str(row['timestamp_utc'].isoformat()) if hasattr(row.get('timestamp_utc'), 'isoformat') else last_ts
        reg_obj = p15_stocks.get(sym)
        sym_out: dict[str, Any] = {}

        for h in HORIZONS:
            p14_rec = (p14_fc.get(sym) or {}).get(h)
            sigs = [
                adapt_ai_forecast(sym, h, p14_rec, reliability=ai_rel_by_h[h]),
                adapt_technical(sym, row, ts),
                adapt_market_regime(sym, reg_obj),
                adapt_volume(sym, row, ts),
                adapt_sector(sym, row, market_ret5, ts),
                adapt_market_breadth(sym, breadth_pct_pos, ts),
            ]
            exp_gross = float(p14_rec.get('expected_change_percent', 0.0)) if p14_rec else 0.0
            res = evaluate_stock_horizon_consensus(
                symbol=sym,
                horizon=h,
                signals=sigs,
                expected_gross_move_pct=exp_gross,
                trading_days=trading_days,
                timestamp=ts,
            )
            # Compact per-stock snapshot (omit duplicate full evidence blobs in JSON bundle)
            sym_out[h] = {
                k: res[k] for k in (
                    'symbol', 'horizon', 'timestamp', 'decision', 'decision_reason',
                    'consensus_score', 'trade_quality_score', 'trade_quality_status',
                    'expected_gross_move_pct', 'estimated_round_trip_cost_pct', 'expected_net_move_pct',
                    'clears_cost', 'bullish_sources', 'bearish_sources', 'neutral_sources',
                    'unavailable_sources', 'conflicts', 'weights_used',
                )
            }
            sym_out[h]['source_directions'] = {s['source']: s['direction'] for s in sigs}

            if h == '1H':
                for s in sigs:
                    sign = DIR_TO_SIGN.get(s['direction'])
                    corr_matrix_inputs[s['source']].append(0.0 if sign is None else sign)

        universe_results[sym] = sym_out

    for h in HORIZONS:
        c = Counter(universe_results[sym][h]['decision'] for sym in universe_results)
        decision_dist_by_h[h] = dict(c)

    pairwise_corr = compute_pairwise_correlation(corr_matrix_inputs)

    source_reliability = {
        'AI_FORECAST': {'reliability_score': round(float(np.mean(list(ai_rel_by_h.values()))), 3), 'status': 'PRACTICE_ONLY', 'note': 'Phase 14 beat baseline on 2H/3H, tied on 30M/1H (5d data)'},
        'TECHNICAL': {'reliability_score': 0.45, 'status': 'EXPERIMENTAL', 'note': 'Standard EMA/RSI/MACD proxy; correlated with AI_FORECAST'},
        'MARKET_REGIME': {'reliability_score': 0.50, 'status': 'PRACTICE_ONLY', 'note': 'Phase 15 transparent rule-based baseline with 2-bar hysteresis'},
        'VOLUME': {'reliability_score': 0.40, 'status': 'EXPERIMENTAL', 'note': 'OHLCV RelVol proxy; cannot identify institutional identity'},
        'SECTOR': {'reliability_score': 0.42, 'status': 'EXPERIMENTAL', 'note': 'Relative strength vs sector/Nifty proxy'},
        'MARKET_BREADTH': {'reliability_score': 0.48, 'status': 'PRACTICE_ONLY', 'note': 'Live Nifty 50 advancing/declining percentage'},
    }

    market_consensus = {
        'timestamp': last_ts,
        'breadth_pct_advancing': round(breadth_pct_pos * 100.0, 1) if breadth_pct_pos is not None else None,
        'market_ret5_pct': round(market_ret5 * 100.0, 3),
        'decision_distribution_by_horizon': decision_dist_by_h,
        'market_regime': (p15.get('market_current') or {}).get('regime_label', 'UNCERTAIN'),
    }

    elapsed = round(time.perf_counter() - t0, 2)
    payload: dict[str, Any] = {
        'phase': 16,
        'consensus_version': CONSENSUS_VERSION,
        'generated_at_utc': now_iso,
        'last_data_timestamp_utc': last_ts,
        'trading_days': trading_days,
        'symbols_count': len(universe_results),
        'elapsed_sec': elapsed,
        'production_ready': False,
        'auto_execute': False,
        'risk_engine_override': False,
        'source_groups': SOURCE_GROUPS,
        'base_weights': BASE_WEIGHTS,
        'group_max_weights': GROUP_MAX_WEIGHT,
        'source_reliability': source_reliability,
        'pairwise_correlation_1h': pairwise_corr,
        'market_consensus': market_consensus,
        'universe': universe_results,
    }

    Path(out_summary).parent.mkdir(parents=True, exist_ok=True)
    Path(out_summary).write_text(json.dumps(payload, indent=2), encoding='utf-8')

    compact = json.dumps(payload, separators=(',', ':'))
    Path(out_snapshot_json).parent.mkdir(parents=True, exist_ok=True)
    Path(out_snapshot_json).write_text(compact, encoding='utf-8')

    header = '# Auto-generated Phase 16 read-only snapshot for reliable Vercel serverless bundling.\n'
    Path(out_snapshot_py).write_text(header + 'SNAPSHOT_JSON = ' + repr(compact) + '\n', encoding='utf-8')

    return payload


if __name__ == '__main__':
    res = run_phase16_consensus()
    print(f"Phase 16 completed in {res['elapsed_sec']}s | symbols={res['symbols_count']} | days={res['trading_days']}")
    print("  Breadth advancing %:", res['market_consensus']['breadth_pct_advancing'])
    for h, dist in res['market_consensus']['decision_distribution_by_horizon'].items():
        print(f"  {h}: {dist}")
