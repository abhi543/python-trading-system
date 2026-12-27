"""Configurable Risk Profile Settings (Phase 10) — all monetary values in INR."""
from dataclasses import dataclass, asdict
from typing import Any


@dataclass(frozen=True)
class RiskProfile:
    total_capital: float = 20000.0
    max_risk_per_trade_pct: float = 1.0        # 1% of capital per trade
    max_daily_loss_pct: float = 3.0            # 3% daily loss limit -> account restricted
    max_open_positions: int = 4
    max_trades_per_day: int = 6
    max_stock_exposure_pct: float = 25.0       # max 25% of capital in one stock
    max_sector_exposure_pct: float = 40.0      # max 40% of capital in one sector
    max_portfolio_exposure_pct: float = 80.0   # max 80% total deployed capital
    min_risk_reward_ratio: float = 1.5
    max_consecutive_losses: int = 3

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> 'RiskProfile':
        if not data:
            return cls()
        defaults = asdict(cls())
        merged = {}
        for k, d in defaults.items():
            raw = data.get(k, d)
            merged[k] = int(raw) if isinstance(d, int) else float(raw)
        return cls(**merged)
