"""
Regime-to-Strategy Compatibility Matrix (Phase 15).

Evaluates ONLY existing strategies — creates ZERO new strategies.
Compatibility NEVER overrides the independent Phase 13 Risk Engine.
"""
from __future__ import annotations

from typing import Any

# Existing platform strategies only (no new strategies introduced in Phase 15)
EXISTING_STRATEGIES: tuple[str, ...] = (
    'TREND_FOLLOWING_LONG',
    'MOMENTUM_CONTINUATION',
    'TREND_FOLLOWING_SHORT',
    'MEAN_REVERSION_RANGE',
    'BREAKOUT_CONFIRMATION',
    'BRAIN_V1_HYBRID',
)


def evaluate_strategy_compatibility(regime_obj: dict[str, Any]) -> dict[str, Any]:
    """Return compatibility status & conservative rationale for each existing strategy."""
    label = str(regime_obj.get('regime_label', 'UNCERTAIN')).upper()
    vol_state = str(regime_obj.get('volatility_state', 'NORMAL_VOLATILITY')).upper()
    conf = float(regime_obj.get('confidence', 0.0) or 0.0)

    decisions: dict[str, dict[str, str]] = {}

    if label in ('STRONG_BULLISH', 'WEAK_BULLISH'):
        decisions['TREND_FOLLOWING_LONG'] = {'status': 'ELIGIBLE', 'reason': f'Aligned with {label} trend'}
        decisions['MOMENTUM_CONTINUATION'] = {'status': 'ELIGIBLE' if label == 'STRONG_BULLISH' else 'CAUTION', 'reason': 'Requires momentum confirmation'}
        decisions['TREND_FOLLOWING_SHORT'] = {'status': 'BLOCKED', 'reason': 'Counter-trend short in bullish regime'}
        decisions['MEAN_REVERSION_RANGE'] = {'status': 'CAUTION', 'reason': 'Trending market risks range fade'}
        decisions['BREAKOUT_CONFIRMATION'] = {'status': 'ELIGIBLE', 'reason': 'Upside breakouts supported by trend'}
        decisions['BRAIN_V1_HYBRID'] = {'status': 'CAUTION', 'reason': 'Practice-only until >=30 trading days'}
    elif label in ('STRONG_BEARISH', 'WEAK_BEARISH'):
        decisions['TREND_FOLLOWING_LONG'] = {'status': 'BLOCKED', 'reason': 'Counter-trend long in bearish regime'}
        decisions['MOMENTUM_CONTINUATION'] = {'status': 'ELIGIBLE' if label == 'STRONG_BEARISH' else 'CAUTION', 'reason': 'Downside continuation only'}
        decisions['TREND_FOLLOWING_SHORT'] = {'status': 'ELIGIBLE', 'reason': f'Aligned with {label} trend'}
        decisions['MEAN_REVERSION_RANGE'] = {'status': 'CAUTION', 'reason': 'Falling-knife fade risk'}
        decisions['BREAKOUT_CONFIRMATION'] = {'status': 'ELIGIBLE', 'reason': 'Breakdown confirmation only'}
        decisions['BRAIN_V1_HYBRID'] = {'status': 'CAUTION', 'reason': 'Practice-only until >=30 trading days'}
    elif label == 'SIDEWAYS':
        decisions['TREND_FOLLOWING_LONG'] = {'status': 'CAUTION', 'reason': 'Whipsaw risk in range-bound market'}
        decisions['MOMENTUM_CONTINUATION'] = {'status': 'BLOCKED', 'reason': 'Low trend persistence in sideways market'}
        decisions['TREND_FOLLOWING_SHORT'] = {'status': 'CAUTION', 'reason': 'Whipsaw risk in range-bound market'}
        decisions['MEAN_REVERSION_RANGE'] = {'status': 'ELIGIBLE', 'reason': 'Range-bound conditions suit mean reversion'}
        decisions['BREAKOUT_CONFIRMATION'] = {'status': 'CAUTION', 'reason': 'Require volume & retest confirmation'}
        decisions['BRAIN_V1_HYBRID'] = {'status': 'CAUTION', 'reason': 'Practice-only until >=30 trading days'}
    else:  # TRANSITION / UNCERTAIN
        for s in EXISTING_STRATEGIES:
            decisions[s] = {'status': 'RESTRICTED', 'reason': 'Uncertain/transition regime — require stronger evidence'}

    # Volatility overlay (coexisting condition — never changes live risk limits automatically)
    vol_note = 'Normal volatility.'
    if vol_state == 'HIGH_VOLATILITY':
        vol_note = 'HIGH_VOLATILITY detected: recommend smaller position size & stricter risk validation.'
    elif vol_state == 'LOW_VOLATILITY':
        vol_note = 'LOW_VOLATILITY detected: verify expected move exceeds NSE round-trip costs.'

    return {
        'regime_label': label,
        'volatility_state': vol_state,
        'confidence': round(conf, 4),
        'risk_engine_override': False,
        'volatility_guidance': vol_note,
        'strategies': decisions,
    }
