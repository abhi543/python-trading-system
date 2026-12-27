"""Centralized Strategy Registry referencing existing platform strategies (Phase 22)."""
from __future__ import annotations

from typing import Any

# Correlation families prevent correlated strategies from double-voting
STRATEGY_REGISTRY: dict[str, dict[str, Any]] = {
    'TREND_FOLLOWING_LONG': {
        'strategy_id': 'TREND_FOLLOWING_LONG',
        'name': 'Trend Following (Long)',
        'category': 'TREND_FOLLOWING',
        'correlation_family': 'BULL_TREND',
        'preferred_regimes': ['STRONG_BULLISH', 'WEAK_BULLISH'],
        'avoid_regimes': ['STRONG_BEARISH', 'WEAK_BEARISH', 'HIGH_VOLATILITY'],
        'required_indicators': ['ema_9', 'ema_20', 'ema_50'],
        'min_trades_for_evidence': 20,
        'risk_profile': 'MEDIUM',
    },
    'MOMENTUM_CONTINUATION': {
        'strategy_id': 'MOMENTUM_CONTINUATION',
        'name': 'Momentum Continuation',
        'category': 'MOMENTUM',
        'correlation_family': 'BULL_TREND',
        'preferred_regimes': ['STRONG_BULLISH', 'STRONG_BEARISH'],
        'avoid_regimes': ['SIDEWAYS', 'LOW_VOLATILITY'],
        'required_indicators': ['rsi_14', 'macd_hist', 'ret_5'],
        'min_trades_for_evidence': 20,
        'risk_profile': 'MEDIUM_HIGH',
    },
    'TREND_FOLLOWING_SHORT': {
        'strategy_id': 'TREND_FOLLOWING_SHORT',
        'name': 'Trend Following (Short)',
        'category': 'TREND_FOLLOWING',
        'correlation_family': 'BEAR_TREND',
        'preferred_regimes': ['STRONG_BEARISH', 'WEAK_BEARISH'],
        'avoid_regimes': ['STRONG_BULLISH', 'WEAK_BULLISH'],
        'required_indicators': ['ema_9', 'ema_20', 'ema_50'],
        'min_trades_for_evidence': 20,
        'risk_profile': 'MEDIUM',
    },
    'BREAKOUT_CONFIRMATION': {
        'strategy_id': 'BREAKOUT_CONFIRMATION',
        'name': 'Breakout Confirmation',
        'category': 'BREAKOUT',
        'correlation_family': 'BREAKOUT',
        'preferred_regimes': ['STRONG_BULLISH', 'STRONG_BEARISH', 'VOLATILITY_EXPANSION'],
        'avoid_regimes': ['LOW_VOLATILITY', 'UNCERTAIN'],
        'required_indicators': ['rvol_20', 'atr_pct_14'],
        'min_trades_for_evidence': 20,
        'risk_profile': 'HIGH',
    },
    'MEAN_REVERSION_RANGE': {
        'strategy_id': 'MEAN_REVERSION_RANGE',
        'name': 'Mean Reversion (Range)',
        'category': 'MEAN_REVERSION',
        'correlation_family': 'RANGE',
        'preferred_regimes': ['SIDEWAYS', 'LOW_VOLATILITY'],
        'avoid_regimes': ['STRONG_BULLISH', 'STRONG_BEARISH', 'VOLATILITY_EXPANSION'],
        'required_indicators': ['rsi_14', 'bb_width'],
        'min_trades_for_evidence': 20,
        'risk_profile': 'MEDIUM',
    },
    'BRAIN_V1_HYBRID': {
        'strategy_id': 'BRAIN_V1_HYBRID',
        'name': 'Alpha Brain v1 (Hybrid AI)',
        'category': 'AI_PREDICTION',
        'correlation_family': 'AI_HYBRID',
        'preferred_regimes': ['STRONG_BULLISH', 'WEAK_BULLISH', 'STRONG_BEARISH', 'WEAK_BEARISH', 'SIDEWAYS'],
        'avoid_regimes': ['TRANSITION', 'UNCERTAIN'],
        'required_indicators': ['phase14_forecast', 'phase15_regime', 'phase16_consensus'],
        'min_trades_for_evidence': 30,
        'risk_profile': 'CONSERVATIVE_PRACTICE',
    },
}


def list_strategies() -> list[dict[str, Any]]:
    return list(STRATEGY_REGISTRY.values())
