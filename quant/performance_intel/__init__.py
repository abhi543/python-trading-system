"""
Phase 21 — Trading Performance Intelligence & Controlled Self-Learning Engine.

Strictly read/research/shadow-testing only:
- NEVER modifies live strategy configurations automatically.
- NEVER promotes shadow candidates without explicit human approval.
- NEVER fabricates trades, P&L, or accuracy metrics.
"""
from quant.performance_intel.analytics import compute_performance_metrics
from quant.performance_intel.strategy_eval import classify_strategies
from quant.performance_intel.failure_analysis import analyze_trade_factors
from quant.performance_intel.optimization import (
    detect_performance_degradation,
    ShadowCandidateRegistry,
    shadow_registry,
)

__all__ = [
    'compute_performance_metrics',
    'classify_strategies',
    'analyze_trade_factors',
    'detect_performance_degradation',
    'ShadowCandidateRegistry',
    'shadow_registry',
]
