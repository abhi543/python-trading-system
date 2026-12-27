"""
Phase 14 Multi-Horizon Forecast Service (read-only serving layer).

Reads the latest verified Phase 14 snapshot (`app/data/phase14_snapshot.json` or
`data/models/phase14_multi_horizon_summary.json`) without blocking Flask on model training.
NEVER fabricates forecasts when the snapshot is missing.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.models.ml_models import ModelPredictionRow

_APP_DIR = Path(__file__).resolve().parent.parent
_REPO_DIR = _APP_DIR.parent
_CANDIDATE_PATHS = (
    _REPO_DIR / 'data' / 'models' / 'phase14_multi_horizon_summary.json',
    _APP_DIR / 'data' / 'phase14_snapshot.json',
)

_CACHE: dict[str, Any] = {'mtime': None, 'data': None}


def _resolve_snapshot_path() -> Path | None:
    for p in _CANDIDATE_PATHS:
        if p.exists():
            return p
    return None


def load_phase14_snapshot() -> dict[str, Any] | None:
    path = _resolve_snapshot_path()
    if path is not None:
        mtime = path.stat().st_mtime
        if _CACHE['data'] is not None and _CACHE['mtime'] == mtime:
            return _CACHE['data']
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            _CACHE['mtime'] = mtime
            _CACHE['data'] = data
            return data
        except Exception:
            pass
    # Fallback for Vercel serverless bundles where loose .json files are not traced
    if _CACHE['data'] is not None:
        return _CACHE['data']
    try:
        from app.data.phase14_snapshot_data import SNAPSHOT_JSON
        data = json.loads(SNAPSHOT_JSON)
        _CACHE['mtime'] = -1
        _CACHE['data'] = data
        return data
    except Exception:
        return None


def _normalize_symbol(symbol: str, available: dict[str, Any]) -> str | None:
    raw = (symbol or '').strip().upper()
    if raw in available:
        return raw
    if not raw.endswith('.NS') and f'{raw}.NS' in available:
        return f'{raw}.NS'
    return None


def get_forecasts_table(
    *,
    symbol: str | None = None,
    horizon: str | None = None,
    direction: str | None = None,
    data_quality: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    snap = load_phase14_snapshot()
    if not snap:
        return {
            'success': False,
            'error': 'Phase 14 forecast snapshot not generated yet. Run quant.forecasting.engine.',
            'rows': [],
            'total': 0,
        }

    forecasts = snap.get('forecasts') or {}
    sym_filter = (symbol or '').strip().upper()
    hor_filter = (horizon or '').strip().upper()
    dir_filter = (direction or '').strip().upper()
    dq_filter = (data_quality or '').strip().upper()

    rows = []
    for sym in sorted(forecasts.keys()):
        if sym_filter and sym_filter not in sym:
            continue
        by_h = forecasts[sym]
        if hor_filter:
            rec = by_h.get(hor_filter)
            if not rec:
                continue
            if dir_filter and rec.get('direction') != dir_filter:
                continue
            if dq_filter and dq_filter not in str(rec.get('data_quality', '')).upper():
                continue
            rows.append({
                'symbol': sym,
                'current_price': rec['current_price'],
                'horizons': {hor_filter: rec},
                'reliability': rec.get('reliability_label', 'INSUFFICIENT_DATA'),
                'data_quality': rec.get('data_quality'),
                'data_timestamp': rec.get('data_timestamp'),
            })
        else:
            if dir_filter:
                if not any(r.get('direction') == dir_filter for r in by_h.values()):
                    continue
            if dq_filter:
                if not any(dq_filter in str(r.get('data_quality', '')).upper() for r in by_h.values()):
                    continue
            any_rec = next(iter(by_h.values()), {})
            rows.append({
                'symbol': sym,
                'current_price': any_rec.get('current_price'),
                'horizons': by_h,
                'reliability': any_rec.get('reliability_label', 'INSUFFICIENT_DATA'),
                'data_quality': any_rec.get('data_quality'),
                'data_timestamp': any_rec.get('data_timestamp'),
            })

    total = len(rows)
    sliced = rows[max(0, offset):max(0, offset) + max(1, min(limit, 200))]
    return {
        'success': True,
        'phase': 14,
        'model_version': snap.get('model_version'),
        'dataset_version': snap.get('dataset_version'),
        'generated_at_utc': snap.get('generated_at_utc'),
        'last_data_timestamp_utc': snap.get('last_data_timestamp_utc'),
        'trading_days': snap.get('trading_days'),
        'production_ready': False,
        'total': total,
        'limit': limit,
        'offset': offset,
        'rows': sliced,
    }


def get_symbol_forecast(symbol: str, horizon: str | None = None) -> dict[str, Any]:
    snap = load_phase14_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 14 snapshot unavailable'}
    forecasts = snap.get('forecasts') or {}
    key = _normalize_symbol(symbol, forecasts)
    if not key:
        return {'success': False, 'error': f'Symbol not found in Phase 14 universe: {symbol}'}

    by_h = forecasts[key]
    if horizon:
        h = horizon.strip().upper()
        rec = by_h.get(h)
        if not rec:
            return {'success': False, 'error': f'Unsupported horizon {horizon}. Use 30M, 1H, 2H, or 3H.'}
        return {'success': True, 'symbol': key, 'horizon': h, 'forecast': rec}

    return {
        'success': True,
        'symbol': key,
        'model_version': snap.get('model_version'),
        'trading_days': snap.get('trading_days'),
        'forecasts': by_h,
    }


def get_performance_report() -> dict[str, Any]:
    snap = load_phase14_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 14 snapshot unavailable'}
    return {
        'success': True,
        'phase': 14,
        'model_version': snap.get('model_version'),
        'dataset_version': snap.get('dataset_version'),
        'trading_days': snap.get('trading_days'),
        'feature_count': snap.get('feature_count'),
        'train_elapsed_sec': snap.get('train_elapsed_sec'),
        'production_ready': False,
        'promotion_gate_note': snap.get('promotion_gate_note'),
        'horizons': snap.get('horizons'),
    }


def get_model_health_report() -> dict[str, Any]:
    snap = load_phase14_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 14 snapshot unavailable'}
    return {
        'success': True,
        'phase': 14,
        'model_version': snap.get('model_version'),
        'trading_days': snap.get('trading_days'),
        'production_ready': False,
        'auto_retrain_enabled': False,
        'auto_promote_enabled': False,
        'health': snap.get('health'),
    }


def get_symbol_history(symbol: str, limit: int = 100) -> dict[str, Any]:
    """Read real logged historical predictions from Neon/SQLite (never fabricated)."""
    raw = (symbol or '').strip().upper()
    candidates = [raw] if raw.endswith('.NS') else [raw, f'{raw}.NS']
    try:
        rows = (
            ModelPredictionRow.query
            .filter(ModelPredictionRow.symbol.in_(candidates))
            .order_by(ModelPredictionRow.timestamp_utc.desc())
            .limit(max(1, min(limit, 500)))
            .all()
        )
        items = [{
            'id': r.id,
            'symbol': r.symbol,
            'timestamp_utc': r.timestamp_utc.isoformat() if r.timestamp_utc else None,
            'horizon': r.horizon,
            'reference_price': float(r.reference_price),
            'predicted_direction': r.predicted_direction,
            'prob_up': float(r.prob_up),
            'prob_neutral': float(r.prob_neutral),
            'prob_down': float(r.prob_down),
            'q10_price': float(r.q10_price),
            'q50_price': float(r.q50_price),
            'q90_price': float(r.q90_price),
            'model_id': r.model_id,
            'model_version': r.model_version,
            'data_quality_status': r.data_quality_status,
            'decision_status': r.decision_status,
        } for r in rows] if rows else []
        return {
            'success': True,
            'symbol': raw,
            'count': len(items),
            'note': 'Persistent DB prediction ledger (no fabricated history).' if items else 'No logged predictions yet for this symbol.',
            'history': items,
        }
    except Exception as e:
        return {'success': False, 'symbol': raw, 'count': 0, 'history': [], 'error': str(e)}
