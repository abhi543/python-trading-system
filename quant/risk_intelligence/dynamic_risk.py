"""
Conservative Dynamic Risk Adjustment Layer (Phase 17).

CRITICAL RULES:
- `size_multiplier` is ALWAYS clamped to [0.0, 1.0].
- Dynamic adjustments may ONLY reduce risk or block trades.
- They NEVER increase Phase 13 hard risk limits.
"""
from __future__ import annotations

from typing import Any


def evaluate_dynamic_risk_adjustment(
    *,
    regime_label: str = 'UNCERTAIN',
    volatility_state: str = 'NORMAL_VOLATILITY',
    drawdown_pct: float = 0.0,
    consecutive_losses: int = 0,
    data_stale: bool = False,
    broker_inconsistent: bool = False,
    consensus_conflicts: bool = False,
) -> dict[str, Any]:
    """Return conservative multiplier <= 1.0, action, and auditable reasons."""
    mult = 1.0
    reasons: list[str] = []
    action = 'ALLOW'

    if broker_inconsistent:
        return {
            'size_multiplier': 0.0,
            'action': 'MANUAL_REVIEW_REQUIRED',
            'reasons': ['Broker reconciliation inconsistent or unavailable — blocking new entries'],
            'can_increase_hard_limits': False,
        }

    if data_stale:
        mult = min(mult, 0.50)
        reasons.append('Market data stale/delayed: capping size at 50%')

    if volatility_state.upper() == 'HIGH_VOLATILITY':
        mult = min(mult, 0.50)
        reasons.append('HIGH_VOLATILITY regime: reducing size to 50%')

    if regime_label.upper() in ('TRANSITION', 'UNCERTAIN'):
        mult = min(mult, 0.60)
        reasons.append(f'{regime_label} regime: reducing size to 60%')

    if consensus_conflicts:
        mult = min(mult, 0.50)
        reasons.append('Phase 16 consensus conflict flagged: reducing size to 50%')

    if drawdown_pct >= 2.0:
        return {
            'size_multiplier': 0.0,
            'action': 'TEMPORARILY_BLOCKED',
            'reasons': reasons + [f'Drawdown {drawdown_pct:.2f}% >= 2.0%: blocking new entries'],
            'can_increase_hard_limits': False,
        }
    if drawdown_pct >= 1.0:
        mult = min(mult, 0.50)
        reasons.append(f'Drawdown {drawdown_pct:.2f}% >= 1.0%: reducing size to 50%')

    if consecutive_losses >= 3:
        return {
            'size_multiplier': 0.0,
            'action': 'TEMPORARILY_BLOCKED',
            'reasons': reasons + [f'{consecutive_losses} consecutive losses: cooldown active'],
            'can_increase_hard_limits': False,
        }
    if consecutive_losses == 2:
        mult = min(mult, 0.50)
        reasons.append('2 consecutive losses: reducing size to 50%')

    if mult < 1.0:
        action = 'REDUCE_SIZE'

    return {
        'size_multiplier': round(max(0.0, min(1.0, mult)), 4),
        'action': action,
        'reasons': reasons or ['Normal risk posture (no reduction triggered)'],
        'can_increase_hard_limits': False,
    }
