"""Configurable thresholds for Phase 20 position & exit management."""
from dataclasses import dataclass, asdict
from typing import Any


@dataclass(frozen=True)
class PositionMgmtConfig:
    # Breakeven & percentage-based trailing stop (aligned with Phase 13 default 1.5%)
    breakeven_activation_pct: float = 1.5
    breakeven_cost_buffer_pct: float = 0.12  # covers round-trip NSE costs
    trailing_stop_activation_pct: float = 2.0
    trailing_stop_distance_pct: float = 1.0  # percentage-based trailing stop
    # Configurable partial profit milestone
    partial_exit_milestone_pct: float = 2.5
    partial_exit_fraction: float = 0.50
    # Holding duration / time-based rule
    max_holding_minutes: int = 180
    stale_after_minutes: int = 15
    # AI confidence deterioration threshold
    ai_exit_warning_drop: float = 0.20

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
