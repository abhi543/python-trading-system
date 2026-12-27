"""
Unified Consensus Decision Engine, Conflict Resolver & Cost Check (Phase 16).

Produces one explainable decision per (symbol, horizon):
- BUY_CANDIDATE
- SELL_CANDIDATE
- HOLD
- NO_TRADE

Hard safety guarantees:
- NEVER places live orders
- NEVER bypasses Phase 13 Risk Engine
- Labels Trade Quality Score explicitly as EXPERIMENTAL until >= 30 trading days exist
"""
from __future__ import annotations

from typing import Any

from quant.consensus.correlation import compute_group_adjusted_weights
from quant.consensus.schema import DIR_TO_SIGN
from quant.models.config import IntradayCostConfig

CONSENSUS_VERSION = 'phase16-consensus-v1'
_RT_COST_PCT = IntradayCostConfig().round_trip_cost_pct() * 100.0  # e.g. ~0.115%


def evaluate_stock_horizon_consensus(
    *,
    symbol: str,
    horizon: str,
    signals: list[dict[str, Any]],
    expected_gross_move_pct: float = 0.0,
    min_available_sources: int = 4,
    trading_days: int = 5,
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Aggregate 6 normalized intelligence signals with correlation caps & cost check."""
    available = [s for s in signals if s.get('direction') != 'UNAVAILABLE']
    unavailable = [s['source'] for s in signals if s.get('direction') == 'UNAVAILABLE']
    weights = compute_group_adjusted_weights([s['source'] for s in available])

    bull_sources, bear_sources, neutral_sources = [], [], []
    signed_score = 0.0
    total_rel_weight = 0.0

    for s in available:
        src = s['source']
        d = s['direction']
        sign = DIR_TO_SIGN[d]
        w = weights.get(src, 0.0)
        eff = w * max(0.2, float(s.get('reliability', 0.4)))
        if d == 'BULLISH':
            bull_sources.append(src)
        elif d == 'BEARISH':
            bear_sources.append(src)
        else:
            neutral_sources.append(src)
        if sign is not None:
            signed_score += sign * eff * max(0.2, float(s.get('strength', 0.3)))
            total_rel_weight += eff

    norm_score = (signed_score / total_rel_weight) if total_rel_weight > 0 else 0.0
    expected_net_move_pct = round(abs(expected_gross_move_pct) - _RT_COST_PCT, 4)
    clears_cost = expected_net_move_pct > 0.05

    # Explicit conflict detection
    major_conflict = len(bull_sources) >= 2 and len(bear_sources) >= 2
    conflicts: list[str] = []
    if major_conflict:
        conflicts.append(f'Major disagreement: BULLISH={bull_sources} vs BEARISH={bear_sources}')
    elif bull_sources and bear_sources:
        conflicts.append(f'Minor disagreement: BULLISH={bull_sources} vs BEARISH={bear_sources}')

    # Decision rules (conservative; refuses to force BUY/SELL)
    if len(available) < min_available_sources:
        decision = 'NO_TRADE'
        reason = f'Insufficient sources ({len(available)}/{min_available_sources} available)'
    elif major_conflict:
        decision = 'NO_TRADE'
        reason = 'Material conflict between independent intelligence sources'
    elif not clears_cost:
        decision = 'NO_TRADE'
        reason = f'Expected gross move ({abs(expected_gross_move_pct):.2f}%) does not meaningfully clear round-trip cost ({_RT_COST_PCT:.2f}%)'
    elif norm_score >= 0.30 and len(bull_sources) >= 3:
        decision = 'BUY_CANDIDATE'
        reason = f'Bullish consensus ({len(bull_sources)} sources) clears estimated cost'
    elif norm_score <= -0.30 and len(bear_sources) >= 3:
        decision = 'SELL_CANDIDATE'
        reason = f'Bearish consensus ({len(bear_sources)} sources) clears estimated cost'
    elif abs(norm_score) >= 0.15:
        decision = 'HOLD'
        reason = 'Moderate lean only; insufficient conviction for a new entry'
    else:
        decision = 'NO_TRADE'
        reason = 'Weak or balanced evidence'

    # Experimental Trade Quality Score (0–100) — NOT a probability of profit
    tqs_raw = (
        40.0 * abs(norm_score)
        + 25.0 * (len(available) / 6.0)
        + 20.0 * (1.0 if clears_cost else 0.0)
        + 15.0 * (0.0 if major_conflict else (0.5 if (bull_sources and bear_sources) else 1.0))
    )
    trade_quality_score = round(max(0.0, min(100.0, tqs_raw)), 1)

    return {
        'symbol': symbol,
        'horizon': horizon.upper(),
        'timestamp': timestamp,
        'decision': decision,
        'decision_reason': reason,
        'consensus_score': round(norm_score, 4),
        'trade_quality_score': trade_quality_score,
        'trade_quality_status': 'EXPERIMENTAL' if trading_days < 30 else 'VALIDATED',
        'expected_gross_move_pct': round(expected_gross_move_pct, 4),
        'estimated_round_trip_cost_pct': round(_RT_COST_PCT, 4),
        'expected_net_move_pct': expected_net_move_pct,
        'clears_cost': clears_cost,
        'bullish_sources': bull_sources,
        'bearish_sources': bear_sources,
        'neutral_sources': neutral_sources,
        'unavailable_sources': unavailable,
        'conflicts': conflicts,
        'weights_used': weights,
        'signals': signals,
        'production_ready': False,
        'risk_engine_override': False,
        'consensus_version': CONSENSUS_VERSION,
    }
