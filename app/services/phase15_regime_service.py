"""
Phase 15 Adaptive Market Regime Serving Layer (read-only).

Loads the precomputed Phase 15 snapshot from disk or from the bundled Python
module `app/data/phase15_snapshot_data.py` so @vercel/python never drops it.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_APP_DIR = Path(__file__).resolve().parent.parent
_REPO_DIR = _APP_DIR.parent
_CANDIDATE_PATHS = (
    _REPO_DIR / 'data' / 'models' / 'phase15_regime_summary.json',
    _APP_DIR / 'data' / 'phase15_snapshot.json',
)
_CACHE: dict[str, Any] = {'mtime': None, 'data': None}


def load_phase15_snapshot() -> dict[str, Any] | None:
    for p in _CANDIDATE_PATHS:
        if p.exists():
            mtime = p.stat().st_mtime
            if _CACHE['data'] is not None and _CACHE['mtime'] == mtime:
                return _CACHE['data']
            try:
                data = json.loads(p.read_text(encoding='utf-8'))
                _CACHE['mtime'] = mtime
                _CACHE['data'] = data
                return data
            except Exception:
                pass
    if _CACHE['data'] is not None:
        return _CACHE['data']
    try:
        from app.data.phase15_snapshot_data import SNAPSHOT_JSON
        data = json.loads(SNAPSHOT_JSON)
        _CACHE['mtime'] = -1
        _CACHE['data'] = data
        return data
    except Exception:
        return None


def _resolve_symbol(symbol: str, stocks: dict[str, Any]) -> str | None:
    raw = (symbol or '').strip().upper()
    if raw in stocks:
        return raw
    if not raw.endswith('.NS') and f'{raw}.NS' in stocks:
        return f'{raw}.NS'
    return None


def get_current_regime() -> dict[str, Any]:
    snap = load_phase15_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 15 snapshot unavailable'}
    return {
        'success': True,
        'phase': 15,
        'classifier_version': snap.get('classifier_version'),
        'trading_days': snap.get('trading_days'),
        'last_data_timestamp_utc': snap.get('last_data_timestamp_utc'),
        'production_ready': False,
        'auto_change_risk_limits': False,
        'market_current': snap.get('market_current'),
        'recent_transitions': (snap.get('market_transitions') or [])[-8:],
    }


def get_market_overview(regime_filter: str | None = None, vol_filter: str | None = None) -> dict[str, Any]:
    snap = load_phase15_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 15 snapshot unavailable'}
    stocks = snap.get('stocks') or {}
    rf = (regime_filter or '').strip().upper()
    vf = (vol_filter or '').strip().upper()
    filtered = []
    for sym in sorted(stocks.keys()):
        obj = stocks[sym]
        if rf and rf not in obj.get('regime_label', '') and rf not in obj.get('trend_direction', ''):
            continue
        if vf and vf not in obj.get('volatility_state', ''):
            continue
        filtered.append(obj)
    return {
        'success': True,
        'phase': 15,
        'classifier_version': snap.get('classifier_version'),
        'trading_days': snap.get('trading_days'),
        'generated_at_utc': snap.get('generated_at_utc'),
        'last_data_timestamp_utc': snap.get('last_data_timestamp_utc'),
        'production_ready': False,
        'market_current': snap.get('market_current'),
        'stock_regime_distribution': snap.get('stock_regime_distribution'),
        'volatility_distribution': snap.get('volatility_distribution'),
        'market_regime_distribution': snap.get('market_regime_distribution'),
        'observed_1h_by_regime': snap.get('observed_1h_by_regime'),
        'market_transitions': snap.get('market_transitions'),
        'total_stocks': len(filtered),
        'stocks': filtered,
    }


def get_symbol_regime(symbol: str) -> dict[str, Any]:
    snap = load_phase15_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 15 snapshot unavailable'}
    stocks = snap.get('stocks') or {}
    key = _resolve_symbol(symbol, stocks)
    if not key:
        return {'success': False, 'error': f'Symbol not found: {symbol}'}
    return {'success': True, 'symbol': key, 'regime': stocks[key]}


def get_symbol_regime_history(symbol: str) -> dict[str, Any]:
    snap = load_phase15_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 15 snapshot unavailable'}
    hist_map = snap.get('history_tail') or {}
    key = _resolve_symbol(symbol, hist_map)
    if not key:
        return {'success': False, 'error': f'Symbol history not found: {symbol}'}
    return {
        'success': True,
        'symbol': key,
        'count': len(hist_map[key]),
        'history': hist_map[key],
    }


def get_strategy_compatibility() -> dict[str, Any]:
    snap = load_phase15_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 15 snapshot unavailable'}
    return {
        'success': True,
        'phase': 15,
        'auto_change_risk_limits': False,
        'risk_engine_override': False,
        'compatibility': snap.get('market_strategy_compatibility'),
        'observed_1h_by_regime': snap.get('observed_1h_by_regime'),
    }


def get_regime_model_health() -> dict[str, Any]:
    snap = load_phase15_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 15 snapshot unavailable'}
    days = int(snap.get('trading_days') or 0)
    return {
        'success': True,
        'phase': 15,
        'classifier_version': snap.get('classifier_version'),
        'trading_days': days,
        'status': 'PRACTICE_ONLY' if days < 30 else 'ACTIVE',
        'production_ready': False,
        'auto_retrain_enabled': False,
        'auto_change_risk_limits': False,
        'symbols_count': snap.get('symbols_count'),
        'last_data_timestamp_utc': snap.get('last_data_timestamp_utc'),
        'note': 'Rule-based transparent baseline with hysteresis; requires >=30 trading days before validating ML regime upgrades.',
    }
