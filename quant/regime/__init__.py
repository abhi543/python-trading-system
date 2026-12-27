"""
Phase 15 — Adaptive Market Regime Intelligence Engine.

Supports coexisting trend + volatility + momentum conditions across:
- Market level (Nifty 50 breadth, sector strength)
- Stock level (all 50 NSE Nifty stocks + relative strength)
- Multi-timeframe alignment (5m, 15m, 30m, 1h, daily proxy)
- Hysteresis-guarded regime transition detection
- Strategy compatibility matrix for EXISTING strategies only
- Phase 14 forecast context integration (zero probability inflation)

Never places orders, never bypasses the Risk Engine, never creates new strategies.
"""
from quant.regime.classifier import classify_snapshot_regime, classify_multi_timeframe
from quant.regime.transitions import detect_regime_transitions
from quant.regime.strategy_compat import evaluate_strategy_compatibility

__all__ = [
    'classify_snapshot_regime',
    'classify_multi_timeframe',
    'detect_regime_transitions',
    'evaluate_strategy_compatibility',
]
