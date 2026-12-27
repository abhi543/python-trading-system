"""
Unified Trading Intelligence Score (0-100) — Phase 12.
Combines non-duplicated pillars: prediction reliability, multi-factor confirmation,
regime compatibility, execution quality, and net edge.
HARD RULE: Risk rejection ALWAYS overrides the score -> NO_TRADE.
NOT a probability of profit!
"""
from typing import Any
import numpy as np


def compute_unified_intelligence_score(
    prediction_quality_score: float,
    factor_agreement: float,
    regime_compatible: bool,
    execution_score: float,
    net_return_est_pct: float,
    risk_approved: bool,
    trading_days_history: int = 5,
    min_days: int = 20,
) -> dict[str, Any]:
    deductions: list[str] = []
    if not risk_approved:
        return {'score': 0.0, 'decision': 'NO_TRADE', 'deductions': ['Phase 10 risk control rejected trade'], 'note': 'Risk always overrides score'}

    parts = {
        'prediction_reliability': float(np.clip(prediction_quality_score / 100.0, 0.0, 1.0) * 30.0),
        'multifactor_agreement': float(np.clip(factor_agreement, 0.0, 1.0) * 20.0),
        'regime_compatibility': 15.0 if regime_compatible else 4.0,
        'execution_quality': float(np.clip(execution_score / 100.0, 0.0, 1.0) * 20.0),
        'net_reward_after_costs': float(np.clip(net_return_est_pct / 0.005, 0.0, 1.0) * 15.0) if net_return_est_pct > 0 else 0.0,
    }
    if not regime_compatible:
        deductions.append('Current market regime is unfavorable or uncertain')
    if net_return_est_pct <= 0:
        deductions.append('Estimated return does not clear NSE intraday costs')
    if trading_days_history < min_days:
        deductions.append(f'Low historical depth ({trading_days_history}/{min_days} days)')

    total = round(float(np.clip(sum(parts.values()), 0.0, 100.0)), 1)
    if trading_days_history < min_days or net_return_est_pct <= 0:
        decision = 'NO_TRADE'
    elif total >= 75:
        decision = 'HIGH_QUALITY_OPPORTUNITY'
    elif total >= 55:
        decision = 'ACCEPTABLE_OPPORTUNITY'
    else:
        decision = 'LOW_QUALITY_OPPORTUNITY'

    return {
        'score': total,
        'decision': decision,
        'components': {k: round(v, 1) for k, v in parts.items()},
        'deductions': deductions,
        'note': 'Composite evidence score — NOT probability of profit.',
    }
