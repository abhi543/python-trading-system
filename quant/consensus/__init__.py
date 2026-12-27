"""
Phase 16 — Multi-Model Consensus Intelligence & Unified Trade Decision Engine.

Combines 6 normalized, correlation-controlled intelligence adapters:
1. AI_FORECAST (Phase 14)
2. TECHNICAL (Phase 3 indicators)
3. MARKET_REGIME (Phase 15)
4. VOLUME (relative volume & price-volume confirmation)
5. SECTOR (relative strength vs sector / Nifty proxy)
6. MARKET_BREADTH (universe advancing/declining participation)

Outputs BUY_CANDIDATE / SELL_CANDIDATE / HOLD / NO_TRADE independently for
30M, 1H, 2H, and 3H. Never places orders or bypasses the Risk Engine.
"""
from quant.consensus.schema import DIRECTIONS, DECISIONS, normalize_signal
from quant.consensus.correlation import compute_group_adjusted_weights
from quant.consensus.engine import evaluate_stock_horizon_consensus

__all__ = [
    'DIRECTIONS',
    'DECISIONS',
    'normalize_signal',
    'compute_group_adjusted_weights',
    'evaluate_stock_horizon_consensus',
]
