"""
Phase 15 Chronological Regime Analysis & Snapshot Generator.

Computes:
1. Market-level (Nifty 50 breadth aggregate) regime & transitions across all timestamps.
2. Stock-level regime, coexisting volatility tags, multi-timeframe alignment, and
   hysteresis-guarded transition events for all 50 NSE Nifty stocks.
3. Regime-to-strategy compatibility matrix (existing strategies only).
4. Phase 14 forecast-context attachment (ZERO probability inflation).
5. Chronological forward-return observation by regime (honest sample counts).

Saves:
- data/models/phase15_regime_summary.json
- app/data/phase15_snapshot.json
- app/data/phase15_snapshot_data.py (bundled directly on @vercel/python)
"""
from __future__ import annotations

import json
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from quant.forecasting.targets import normalize_and_dedupe_candles
from quant.regime.classifier import (
    CLASSIFIER_VERSION,
    classify_multi_timeframe,
    classify_snapshot_regime,
)
from quant.regime.strategy_compat import evaluate_strategy_compatibility
from quant.regime.transitions import detect_regime_transitions


def _safe_mean_dict(df_slice: pd.DataFrame, cols: list[str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for c in cols:
        if c in df_slice.columns:
            s = pd.to_numeric(df_slice[c], errors='coerce').replace([np.inf, -np.inf], np.nan).dropna()
            if len(s):
                out[c] = float(s.median())
    return out


def run_phase15_regime_engine(
    features_path: str | Path = 'data/datasets/nifty50_v1/features.parquet',
    phase14_path: str | Path = 'app/data/phase14_snapshot.json',
    out_summary: str | Path = 'data/models/phase15_regime_summary.json',
    out_snapshot_json: str | Path = 'app/data/phase15_snapshot.json',
    out_snapshot_py: str | Path = 'app/data/phase15_snapshot_data.py',
) -> dict[str, Any]:
    t0 = time.perf_counter()
    raw_df = normalize_and_dedupe_candles(pd.read_parquet(features_path))
    n_days = int(raw_df['session_date_ist'].nunique())
    last_ts = str(raw_df['timestamp_utc'].max().isoformat())
    now_iso = datetime.now(timezone.utc).isoformat()

    feat_keys = [
        'close', 'ema_9', 'ema_20', 'ema_50',
        'ret_1', 'ret_5', 'ret_10', 'ret_12', 'ret_20',
        'rsi_14', 'atr_pct_14', 'vol_std_5', 'vol_std_20',
        'rvol_20', 'breadth_pct_positive',
    ]

    # --- 1. Market-level chronological regime timeline (Nifty 50 aggregate) ---
    market_history: list[dict[str, Any]] = []
    for ts, grp in raw_df.groupby('timestamp_utc', sort=True):
        agg = _safe_mean_dict(grp, feat_keys)
        if 'breadth_pct_positive' not in agg and 'ret_1' in grp.columns:
            r = pd.to_numeric(grp['ret_1'], errors='coerce').dropna()
            if len(r):
                agg['breadth_pct_positive'] = float((r > 0).mean())
        market_history.append(
            classify_snapshot_regime(
                agg,
                symbol='NIFTY_50',
                market_scope='MARKET',
                timeframe='5m',
                timestamp_utc=str(ts.isoformat()),
            )
        )

    market_current = market_history[-1] if market_history else {}
    market_transitions = detect_regime_transitions(market_history, min_persistence_bars=2, max_events=25)
    market_dist = dict(Counter(h['regime_label'] for h in market_history))

    # --- 2. Load Phase 14 latest forecasts (optional context attach) ---
    p14_forecasts: dict[str, Any] = {}
    p14_file = Path(phase14_path)
    if p14_file.exists():
        try:
            p14_forecasts = json.loads(p14_file.read_text(encoding='utf-8')).get('forecasts', {})
        except Exception:
            p14_forecasts = {}

    # --- 3. Stock-level regime + MTF alignment + chronological validation stats ---
    stock_regimes: dict[str, Any] = {}
    stock_histories_tail: dict[str, list[dict[str, Any]]] = {}
    stock_dist_counter: Counter[str] = Counter()
    vol_dist_counter: Counter[str] = Counter()
    fwd_1h_by_regime: dict[str, list[float]] = defaultdict(list)

    for sym, grp in raw_df.groupby('symbol', sort=True):
        g = grp.sort_values('timestamp_utc').reset_index(drop=True)
        # Recent tail (last 40 bars) for stock transition detection & compact history
        tail_idx_start = max(0, len(g) - 40)
        sym_hist: list[dict[str, Any]] = []
        for idx in range(tail_idx_start, len(g)):
            row = g.iloc[idx].to_dict()
            reg = classify_snapshot_regime(
                row,
                symbol=str(sym),
                market_scope='STOCK',
                timeframe='5m',
                timestamp_utc=str(g.iloc[idx]['timestamp_utc'].isoformat()),
            )
            sym_hist.append(reg)

        current = sym_hist[-1]
        mtf = classify_multi_timeframe(g)
        transitions = detect_regime_transitions(sym_hist, min_persistence_bars=2, max_events=8)
        compat = evaluate_strategy_compatibility(current)

        # Attach Phase 14 forecast context (read-only, zero probability mutation)
        p14_sym = p14_forecasts.get(str(sym), {})
        current['mtf_alignment'] = mtf
        current['recent_transitions'] = transitions[-4:]
        current['strategy_eligibility_summary'] = {
            k: v['status'] for k, v in compat['strategies'].items()
        }
        current['phase14_directions'] = {
            h: p14_sym[h]['direction'] for h in ('30M', '1H', '2H', '3H') if h in p14_sym
        }
        stock_regimes[str(sym)] = current
        stock_dist_counter[current['regime_label']] += 1
        vol_dist_counter[current['volatility_state']] += 1
        # Keep ultra-compact history (last 12 bars) per symbol for /api/regime/history/<symbol>
        stock_histories_tail[str(sym)] = [
            {
                'timestamp_utc': h['classification_timestamp'],
                'regime_label': h['regime_label'],
                'volatility_state': h['volatility_state'],
                'confidence': h['confidence'],
                'trend_strength': h['trend_strength'],
            }
            for h in sym_hist[-12:]
        ]

        # Chronological forward 1h (12-bar) observation within same IST session
        closes = g['close'].to_numpy(dtype=float)
        sessions = g['session_date_ist'].to_numpy()
        for idx in range(0, len(g) - 12, 6):  # sample every 30m to reduce overlap
            if (
                sessions[idx + 12] != sessions[idx]
                or not np.isfinite(closes[idx])
                or not np.isfinite(closes[idx + 12])
                or closes[idx] <= 0
            ):
                continue
            r_obj = classify_snapshot_regime(g.iloc[idx].to_dict(), symbol=str(sym), market_scope='STOCK')
            fwd_ret = (closes[idx + 12] - closes[idx]) / closes[idx]
            fwd_1h_by_regime[r_obj['regime_label']].append(float(fwd_ret * 100.0))

    # --- 4. Real observed 1h return stats by regime (honest sample sizes) ---
    obs_by_regime: dict[str, Any] = {}
    for label, rets in sorted(fwd_1h_by_regime.items()):
        arr = np.array(rets, dtype=float)
        obs_by_regime[label] = {
            'sample_count': int(len(arr)),
            'mean_fwd_1h_return_pct': round(float(arr.mean()), 4),
            'median_fwd_1h_return_pct': round(float(np.median(arr)), 4),
            'positive_rate_pct': round(float((arr > 0).mean() * 100.0), 1),
            'sufficient_sample': len(arr) >= 200,
        }

    market_compat = evaluate_strategy_compatibility(market_current)
    elapsed = round(time.perf_counter() - t0, 2)

    payload: dict[str, Any] = {
        'phase': 15,
        'classifier_version': CLASSIFIER_VERSION,
        'feature_version': 'v1.0.0',
        'dataset_version': 'nifty50_v1',
        'generated_at_utc': now_iso,
        'last_data_timestamp_utc': last_ts,
        'trading_days': n_days,
        'symbols_count': len(stock_regimes),
        'elapsed_sec': elapsed,
        'production_ready': False,
        'auto_change_risk_limits': False,
        'market_current': market_current,
        'market_strategy_compatibility': market_compat,
        'market_regime_distribution': market_dist,
        'stock_regime_distribution': dict(stock_dist_counter),
        'volatility_distribution': dict(vol_dist_counter),
        'market_transitions': market_transitions[-15:],
        'observed_1h_by_regime': obs_by_regime,
        'stocks': stock_regimes,
        'history_tail': stock_histories_tail,
    }

    Path(out_summary).parent.mkdir(parents=True, exist_ok=True)
    Path(out_summary).write_text(json.dumps(payload, indent=2), encoding='utf-8')

    compact = json.dumps(payload, separators=(',', ':'))
    Path(out_snapshot_json).parent.mkdir(parents=True, exist_ok=True)
    Path(out_snapshot_json).write_text(compact, encoding='utf-8')

    header = '# Auto-generated Phase 15 read-only snapshot for reliable Vercel serverless bundling.\n'
    Path(out_snapshot_py).write_text(header + 'SNAPSHOT_JSON = ' + repr(compact) + '\n', encoding='utf-8')

    return payload


if __name__ == '__main__':
    res = run_phase15_regime_engine()
    print(f"Phase 15 completed in {res['elapsed_sec']}s | days={res['trading_days']} | symbols={res['symbols_count']}")
    print("  Market regime:", res['market_current'].get('regime_label'), "| coexisting:", res['market_current'].get('coexisting_regimes'), "| conf:", res['market_current'].get('confidence'))
    print("  Stock distribution:", res['stock_regime_distribution'])
    print("  Volatility distribution:", res['volatility_distribution'])
    print("  Market transitions detected:", len(res['market_transitions']))
