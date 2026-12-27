"""Evidence-Based Winning & Losing Trade Investigation (Phase 21)."""
from __future__ import annotations

from typing import Any


def analyze_trade_factors(trade: dict[str, Any]) -> dict[str, Any]:
    """
    Tag plausible contributing factors on a completed trade.
    Explicitly distinguishes observed correlation from causation.
    """
    net = float(trade.get('net_pnl', trade.get('pnl', 0.0)) or 0.0)
    factors: list[str] = []
    if net < 0:
        if float(trade.get('slippage_pct', 0.0) or 0.0) > 0.15:
            factors.append('EXCESSIVE_SLIPPAGE')
        if float(trade.get('charges', 0.0) or 0.0) > abs(float(trade.get('gross_pnl', 0.0) or 0.0)):
            factors.append('COST_DRAG_EXCEEDED_MOVE')
        if trade.get('regime_mismatch'):
            factors.append('MARKET_REGIME_MISMATCH')
        if trade.get('weak_volume'):
            factors.append('WEAK_VOLUME_CONFIRMATION')
        if not factors:
            factors.append('DIRECTION_OR_TIMING_LOSS')
        outcome = 'LOSS'
    else:
        if trade.get('regime_aligned'):
            factors.append('FAVORABLE_MARKET_REGIME')
        if trade.get('trailing_stop_used'):
            factors.append('TRAILING_STOP_PROTECTED_GAIN')
        if not factors:
            factors.append('FAVORABLE_PRICE_MOVE')
        outcome = 'WIN'

    return {
        'symbol': trade.get('symbol'),
        'outcome': outcome,
        'net_pnl_inr': round(net, 2),
        'contributing_factors': factors,
        'causal_claim': False,
        'note': 'Observational factor tags only — correlation does not prove causation.',
    }
