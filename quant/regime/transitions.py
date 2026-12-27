"""
Hysteresis-Guarded Regime Transition Detector (Phase 15).

Prevents flickering on single noisy candles by requiring `min_persistence_bars`
consecutive bars in a candidate new regime before recording a transition event.
"""
from __future__ import annotations

from typing import Any


def detect_regime_transitions(
    history: list[dict[str, Any]],
    *,
    min_persistence_bars: int = 2,
    max_events: int = 20,
) -> list[dict[str, Any]]:
    """Scan chronological regime classifications and emit confirmed transition events."""
    if len(history) < 2:
        return []

    events: list[dict[str, Any]] = []
    active_regime = str(history[0].get('regime_label', 'UNCERTAIN'))
    active_vol = str(history[0].get('volatility_state', 'NORMAL_VOLATILITY'))
    candidate_regime: str | None = None
    candidate_count = 0

    for item in history[1:]:
        reg = str(item.get('regime_label', 'UNCERTAIN'))
        vol = str(item.get('volatility_state', 'NORMAL_VOLATILITY'))
        ts = item.get('classification_timestamp')

        # Volatility regime jump (immediate alert on HIGH<->LOW/NORMAL switch)
        if vol != active_vol and ('HIGH_VOLATILITY' in (vol, active_vol)):
            events.append({
                'timestamp_utc': ts,
                'event_type': 'VOLATILITY_SHIFT',
                'from_state': active_vol,
                'to_state': vol,
                'symbol': item.get('symbol'),
                'confidence': item.get('confidence'),
            })
            active_vol = vol

        # Trend regime with hysteresis persistence
        if reg == active_regime:
            candidate_regime = None
            candidate_count = 0
            continue

        if reg == candidate_regime:
            candidate_count += 1
        else:
            candidate_regime = reg
            candidate_count = 1

        if candidate_count >= min_persistence_bars:
            events.append({
                'timestamp_utc': ts,
                'event_type': 'REGIME_TRANSITION',
                'from_state': active_regime,
                'to_state': reg,
                'symbol': item.get('symbol'),
                'confidence': item.get('confidence'),
                'persistence_bars': candidate_count,
            })
            active_regime = reg
            candidate_regime = None
            candidate_count = 0

    return events[-max_events:]
