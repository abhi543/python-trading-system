"""Phase 23 Market Microstructure Serving Layer (read-only, Vercel-safe)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_APP_DIR = Path(__file__).resolve().parent.parent
_REPO_DIR = _APP_DIR.parent
_CANDIDATES = (
    _REPO_DIR / 'data' / 'models' / 'phase23_microstructure_summary.json',
    _APP_DIR / 'data' / 'phase23_snapshot.json',
)
_CACHE: dict[str, Any] = {'mtime': None, 'data': None}


def load_phase23_snapshot() -> dict[str, Any] | None:
    for p in _CANDIDATES:
        if p.exists():
            mt = p.stat().st_mtime
            if _CACHE['data'] is not None and _CACHE['mtime'] == mt:
                return _CACHE['data']
            try:
                data = json.loads(p.read_text(encoding='utf-8'))
                _CACHE['mtime'] = mt
                _CACHE['data'] = data
                return data
            except Exception:
                pass
    if _CACHE['data'] is not None:
        return _CACHE['data']
    try:
        from app.data.phase23_snapshot_data import SNAPSHOT_JSON
        data = json.loads(SNAPSHOT_JSON)
        _CACHE['mtime'] = -1
        _CACHE['data'] = data
        return data
    except Exception:
        return None


def get_microstructure_overview(liq_filter: str | None = None) -> dict[str, Any]:
    snap = load_phase23_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 23 snapshot unavailable'}
    stocks = snap.get('stocks') or {}
    lf = (liq_filter or '').strip().upper()
    rows = [
        v for k, v in sorted(stocks.items())
        if not lf or v.get('liquidity', {}).get('classification') == lf
    ]
    return {
        'success': True,
        'phase': 23,
        'trading_days': snap.get('trading_days'),
        'last_data_timestamp_utc': snap.get('last_data_timestamp_utc'),
        'capabilities': snap.get('capabilities'),
        'liquidity_distribution': snap.get('liquidity_distribution'),
        'entry_quality_distribution': snap.get('entry_quality_distribution'),
        'total_stocks': len(rows),
        'stocks': rows,
    }


def get_symbol_microstructure(symbol: str) -> dict[str, Any]:
    snap = load_phase23_snapshot()
    if not snap:
        return {'success': False, 'error': 'Phase 23 snapshot unavailable'}
    stocks = snap.get('stocks') or {}
    raw = (symbol or '').strip().upper()
    key = raw if raw in stocks else (f'{raw}.NS' if f'{raw}.NS' in stocks else None)
    if not key:
        return {'success': False, 'error': f'Symbol not found: {symbol}'}
    return {'success': True, 'phase': 23, 'symbol': key, 'data': stocks[key]}
