"""
Execution Quality Score (0-100) — Phase 11.
Measures execution suitability ONLY — NOT prediction confidence or probability of profit.
"""
from typing import Any
import numpy as np


def compute_execution_quality_score(
    entry_decision: str,
    liquidity_class: str,
    estimated_slippage_pct: float,
    round_trip_cost_pct: float,
    data_quality_status: str = 'VALID',
) -> dict[str, Any]:
    parts: dict[str, float] = {}
    parts['entry_timing'] = {'ENTER_NOW': 30.0, 'WAIT_FOR_BETTER_ENTRY': 18.0, 'WAIT_FOR_CONFIRMATION': 14.0, 'ENTRY_MISSED': 0.0, 'CANCEL_TRADE': 0.0}.get(entry_decision, 10.0)
    parts['liquidity'] = {'HIGH_LIQUIDITY': 25.0, 'ACCEPTABLE_LIQUIDITY': 18.0, 'LOW_LIQUIDITY': 6.0, 'INSUFFICIENT_DATA': 8.0}.get(liquidity_class, 8.0)
    parts['slippage'] = float(np.clip((1.0 - (estimated_slippage_pct / 0.30)) * 20.0, 0.0, 20.0))
    parts['costs'] = float(np.clip((1.0 - (round_trip_cost_pct / 0.40)) * 15.0, 0.0, 15.0))
    parts['data_freshness'] = 10.0 if data_quality_status in ('VALID', 'OK', 'DELAYED') else 0.0

    score = round(float(np.clip(sum(parts.values()), 0.0, 100.0)), 1)
    if score >= 80:
        band = 'EXCELLENT'
    elif score >= 65:
        band = 'GOOD'
    elif score >= 45:
        band = 'MODERATE'
    else:
        band = 'POOR'

    return {
        'execution_score': score,
        'execution_band': band,
        'components': {k: round(v, 1) for k, v in parts.items()},
        'note': 'Execution quality only — NOT probability of profit.',
    }
