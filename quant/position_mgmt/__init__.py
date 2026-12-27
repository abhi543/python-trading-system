"""
Phase 20 — Intelligent Position Management & Dynamic Exit Optimization Engine.

Runs strictly in PAPER_SHADOW mode (`live_trading_enabled=False`).
Preserves percentage-based trailing stops, prevents stop widening,
prevents duplicate partial exits per milestone, and never bypasses Risk Engine.
"""
from quant.position_mgmt.config import PositionMgmtConfig
from quant.position_mgmt.engine import (
    DECISIONS,
    PositionManagementEngine,
    position_mgmt_engine,
)

__all__ = [
    'DECISIONS',
    'PositionMgmtConfig',
    'PositionManagementEngine',
    'position_mgmt_engine',
]
