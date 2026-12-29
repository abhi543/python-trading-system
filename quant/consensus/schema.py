"""Standardized signal normalization schema for Phase 16."""
from __future__ import annotations

import math
from typing import Any

DIRECTIONS: tuple[str, ...] = ('BULLISH', 'BEARISH', 'NEUTRAL', 'UNAVAILABLE')
DECISIONS: tuple[str, ...] = ('BUY_CANDIDATE', 'SELL_CANDIDATE', 'HOLD', 'NO_TRADE')

# Canonical direction sign mapping (UNAVAILABLE is excluded, never treated as NEUTRAL!)
DIR_TO_SIGN: dict[str, float | None] = {
    'BULLISH': 1.0,
    'BEARISH': -1.0,
    'NEUTRAL': 0.0,
    'UNAVAILABLE': None,
}


def _clamp01(x: Any) -> float:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(v):
        return 0.0
    return round(max(0.0, min(1.0, v)), 4)


def normalize_signal(
    *,
    source: str,
    symbol: str,
    timestamp: str | None,
    direction: str,
    strength: float,
    reliability: float,
    confidence: float,
    data_quality: float = 0.75,
    freshness: str = 'DELAYED',
    evidence: list[str] | None = None,
    warnings: list[str] | None = None,
    source_version: str = 'phase16-v1',
) -> dict[str, Any]:
    d = str(direction or 'UNAVAILABLE').upper()
    if d not in DIRECTIONS:
        d = 'UNAVAILABLE'
    return {
        'source': source.upper(),
        'symbol': symbol,
        'timestamp': timestamp,
        'direction': d,
        'strength': _clamp01(strength),
        'reliability': _clamp01(reliability),
        'confidence': _clamp01(confidence),
        'data_quality': _clamp01(data_quality),
        'freshness': freshness,
        'evidence': list(evidence or [])[:5],
        'warnings': list(warnings or [])[:4],
        'source_version': source_version,
    }
