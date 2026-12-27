"""
Phase 16 Consensus Intelligence Serving Layer (read-only).

Loads from disk or bundled Python module `app/data/phase16_snapshot_data.py`
so @vercel/python always traces and serves it reliably.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_APP_DIR = Path(__file__).resolve().parent.parent
_REPO_DIR = _APP_DIR.parent
_CANDIDATE_PATHS = (
    _REPO_DIR / 'data' / 'models' / 'phase16_consensus_summary.json',
    _APP_DIR / 'data' / 'phase16_snapshot.json',
)
_CACHE: dict[str, Any] = {'mtime': None, 'data': None}


def load_phase16_snapshot() -> dict[str, Any] | None:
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
        from app.data.phase16_snapshot_data import SNAPSHOT_JSON
        data = json.loads(SNAPSHOT_JSON)
        _CACHE['mtime'] = -1
        _CACHE['data'] = data
        return data
    except Exception:
        return None


def _resolve_symbol(symbol: str, uni: dict[str, Any]) -> str | None:
    raw = (symbol or '').strip().upper()
    if raw in uni:
        return raw
    if not raw.endswith('.NS') and f'{raw}.NS' in uni:
        return f'{raw}.NS'
    return None


def get_market_consensus() -> dict[str, Any]:
    snap = load_phase16_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 16 snapshot unavailable'}
    return {
        'success': True,
        'phase': 16,
        'consensus_version': snap.get('consensus_version'),
        'trading_days': snap.get('trading_days'),
        'production_ready': False,
        'auto_execute': False,
        'risk_engine_override': False,
        'market_consensus': snap.get('market_consensus'),
        'source_groups': snap.get('source_groups'),
        'base_weights': snap.get('base_weights'),
        'group_max_weights': snap.get('group_max_weights'),
        'pairwise_correlation_1h': snap.get('pairwise_correlation_1h'),
    }


def get_universe_consensus(
    *,
    horizon: str = '1H',
    decision: str | None = None,
    min_quality: float | None = None,
    limit: int = 60,
    offset: int = 0,
) -> dict[str, Any]:
    snap = load_phase16_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 16 snapshot unavailable'}
    uni = snap.get('universe') or {}
    h = (horizon or '1H').strip().upper()
    dec_f = (decision or '').strip().upper()
    rows = []
    for sym in sorted(uni.keys()):
        rec = uni[sym].get(h)
        if not rec:
            continue
        if dec_f and rec.get('decision') != dec_f:
            continue
        if min_quality is not None and float(rec.get('trade_quality_score', 0)) < min_quality:
            continue
        rows.append(rec)
    total = len(rows)
    sliced = rows[max(0, offset):max(0, offset) + max(1, min(limit, 200))]
    return {
        'success': True,
        'phase': 16,
        'horizon': h,
        'trading_days': snap.get('trading_days'),
        'production_ready': False,
        'total': total,
        'limit': limit,
        'offset': offset,
        'rows': sliced,
    }


def get_symbol_consensus(symbol: str, horizon: str | None = None) -> dict[str, Any]:
    snap = load_phase16_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 16 snapshot unavailable'}
    uni = snap.get('universe') or {}
    key = _resolve_symbol(symbol, uni)
    if not key:
        return {'success': False, 'error': f'Symbol not found: {symbol}'}
    if horizon:
        h = horizon.strip().upper()
        rec = uni[key].get(h)
        if not rec:
            return {'success': False, 'error': f'Unsupported horizon: {horizon}'}
        return {'success': True, 'symbol': key, 'horizon': h, 'consensus': rec}
    return {'success': True, 'symbol': key, 'horizons': uni[key]}


def get_consensus_source_reliability() -> dict[str, Any]:
    snap = load_phase16_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 16 snapshot unavailable'}
    return {
        'success': True,
        'phase': 16,
        'trading_days': snap.get('trading_days'),
        'source_reliability': snap.get('source_reliability'),
        'pairwise_correlation_1h': snap.get('pairwise_correlation_1h'),
    }


def get_consensus_performance() -> dict[str, Any]:
    snap = load_phase16_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 16 snapshot unavailable'}
    return {
        'success': True,
        'phase': 16,
        'trading_days': snap.get('trading_days'),
        'production_ready': False,
        'note': 'Decision distribution & correlation diagnostics (5d practice history; awaiting >=30d live outcomes).',
        'decision_distribution_by_horizon': (snap.get('market_consensus') or {}).get('decision_distribution_by_horizon'),
        'source_reliability': snap.get('source_reliability'),
        'pairwise_correlation_1h': snap.get('pairwise_correlation_1h'),
    }


def get_consensus_history(symbol: str) -> dict[str, Any]:
    """Honest ledger read: returns latest saved consensus snapshot only (zero fabricated history)."""
    snap = load_phase16_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 16 snapshot unavailable'}
    uni = snap.get('universe') or {}
    key = _resolve_symbol(symbol, uni)
    if not key:
        return {'success': False, 'error': f'Symbol not found: {symbol}'}
    items = list(uni[key].values())
    return {
        'success': True,
        'symbol': key,
        'count': len(items),
        'note': 'Latest evaluated snapshot per horizon (persistent outcome matching grows as daily worker runs).',
        'history': items,
    }


def get_consensus_model_health() -> dict[str, Any]:
    snap = load_phase16_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 16 snapshot unavailable'}
    days = int(snap.get('trading_days') or 0)
    return {
        'success': True,
        'phase': 16,
        'consensus_version': snap.get('consensus_version'),
        'trading_days': days,
        'status': 'PRACTICE_ONLY' if days < 30 else 'ACTIVE',
        'production_ready': False,
        'auto_execute': False,
        'risk_engine_override': False,
        'last_data_timestamp_utc': snap.get('last_data_timestamp_utc'),
    }
