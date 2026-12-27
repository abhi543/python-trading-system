"""
Phase 17 — Advanced Risk Intelligence Engine (Shadow-Mode Extension).

Extends Phase 10 (`quant/risk/`) & Phase 13 (`app/services/platform_config.py`).
Hard guarantees:
- SHADOW_MODE by default (`enforcement_mode='SHADOW'`).
- Dynamic adjustments may ONLY reduce risk or block trades (multiplier <= 1.0).
- NEVER modifies centralized production configuration or places live orders.
- Paper & live risk books are strictly separated; Zerodha is NOT_CONNECTED.
"""
from quant.risk_intelligence.portfolio import compute_portfolio_risk_snapshot
from quant.risk_intelligence.dynamic_risk import evaluate_dynamic_risk_adjustment
from quant.risk_intelligence.sizing import evaluate_trade_sizing_and_stop
from quant.risk_intelligence.stress_test import run_portfolio_stress_tests
from quant.risk_intelligence.engine import advanced_risk_engine

__all__ = [
    'compute_portfolio_risk_snapshot',
    'evaluate_dynamic_risk_adjustment',
    'evaluate_trade_sizing_and_stop',
    'run_portfolio_stress_tests',
    'advanced_risk_engine',
]
