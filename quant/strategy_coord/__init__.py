"""
Phase 22 — Adaptive Market Intelligence & Multi-Strategy Coordination Engine.

Orchestrates existing Phases 15 (Regime), 16 (Consensus), 17 (Risk), 19 (Portfolio),
20 (Position Mgmt), and 21 (Performance Intel) WITHOUT duplicating any engine.
Risk Engine remains final authority; live trading stays OFF.
"""
from quant.strategy_coord.registry import STRATEGY_REGISTRY, list_strategies
from quant.strategy_coord.coordinator import (
    score_and_rank_strategies,
    coordinate_signals,
    evaluate_no_trade_conditions,
)

__all__ = [
    'STRATEGY_REGISTRY',
    'list_strategies',
    'score_and_rank_strategies',
    'coordinate_signals',
    'evaluate_no_trade_conditions',
]
