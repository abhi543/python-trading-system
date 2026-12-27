"""
Unified Multi-Factor Signal Generation Engine (Phase 9).
Combines normalized technical/market factors with Phase 4-8 ML probabilities.
Uses transparent EQUAL default weights (never claiming unvalidated weights are optimal).
Distinguishes research signal classifications from executable trading orders.
"""
from typing import Any
import numpy as np


def generate_unified_signal(
    factor_scores: dict[str, float | None],
    prob_up: float,
    prob_down: float,
    prob_neutral: float,
    net_return_est_pct: float,
    trading_days_history: int = 5,
    health_status: str = 'INSUFFICIENT_DATA',
    min_days: int = 20,
    factor_weights: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Produce bullish/bearish evidence scores, explanations, and 7-state signal classification."""
    ml_score = float(np.clip(prob_up - prob_down, -1.0, 1.0))
    components: dict[str, float] = {'ml_forecast': round(ml_score, 3)}
    for k in ('trend', 'momentum', 'volume', 'price_action', 'relative_strength', 'mtf_alignment'):
        v = factor_scores.get(k)
        if v is not None and np.isfinite(v):
            components[k] = float(v)

    # Default equal weights across available factors (transparent, non-overfitted)
    if factor_weights:
        ws = {k: max(0.0, float(factor_weights.get(k, 1.0))) for k in components}
    else:
        ws = {k: 1.0 for k in components}
    total_w = sum(ws.values()) or 1.0

    net_score = sum((ws[k] / total_w) * components[k] for k in components)
    bullish_score = sum((ws[k] / total_w) * max(0.0, components[k]) for k in components)
    bearish_score = sum((ws[k] / total_w) * max(0.0, -components[k]) for k in components)

    signs = [np.sign(v) for v in components.values() if abs(v) >= 0.15]
    if signs:
        dom = 1.0 if net_score >= 0 else -1.0
        agreement = sum(1 for s in signs if s == dom) / len(signs)
    else:
        agreement = 0.0

    supporting = [k for k, v in components.items() if (v > 0.15 if net_score >= 0 else v < -0.15)]
    contradicting = [k for k, v in components.items() if (v < -0.15 if net_score >= 0 else v > 0.15)]

    if trading_days_history < min_days or health_status == 'INSUFFICIENT_DATA':
        signal = 'INSUFFICIENT_DATA'
    elif health_status in ('DEGRADED', 'SUSPENDED') or abs(net_return_est_pct) <= 0 or net_return_est_pct <= 0:
        signal = 'NO_TRADE'
    elif net_score >= 0.55 and agreement >= 0.70:
        signal = 'STRONG_BUY_CANDIDATE'
    elif net_score >= 0.25 and agreement >= 0.55:
        signal = 'BUY_CANDIDATE'
    elif net_score <= -0.55 and agreement >= 0.70:
        signal = 'STRONG_SELL_CANDIDATE'
    elif net_score <= -0.25 and agreement >= 0.55:
        signal = 'SELL_CANDIDATE'
    else:
        signal = 'NEUTRAL'

    return {
        'signal': signal,
        'bullish_score': round(float(bullish_score * 100.0), 1),
        'bearish_score': round(float(bearish_score * 100.0), 1),
        'net_score': round(float(net_score * 100.0), 1),
        'factor_agreement': round(float(agreement), 3),
        'supporting_factors': supporting,
        'contradicting_factors': contradicting,
        'components': components,
        'weight_mode': 'CUSTOM' if factor_weights else 'EQUAL_DEFAULT',
        'research_only': True,
    }
