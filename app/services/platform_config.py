"""
Central Single-Source-of-Truth Platform Configuration (Phase 13).
Resolves all conflicting trading/risk/margin/position settings discovered in the audit.
Validated, versioned, and auditable. Changes NEVER retroactively modify open positions.
"""
import math
from copy import deepcopy
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class AuthoritativeTradingConfig:
    config_version: str = 'phase13-v1'
    # Capital & Margin (INR)
    starting_capital_inr: float = 20000.0
    margin_per_trade_inr: float = 1000.0
    max_leverage: float = 5.0
    max_margin_utilization_pct: float = 80.0
    # Position & Exposure Caps
    max_simultaneous_positions: int = 4
    max_positions_per_stock: int = 1
    max_trades_per_day: int = 6
    max_stock_exposure_pct: float = 25.0
    max_sector_exposure_pct: float = 40.0
    max_portfolio_exposure_pct: float = 80.0
    # Risk Limits
    max_risk_per_trade_pct: float = 1.0
    soft_daily_loss_alert_pct: float = 1.0
    max_daily_loss_pct: float = 3.0
    max_consecutive_losses: int = 3
    min_risk_reward_ratio: float = 1.5
    # Exits (resolved conflict: +1% vs +2% -> +1.5% + dynamic round-trip cost buffer)
    breakeven_activation_pct: float = 1.5
    atr_trail_multiplier: float = 1.5
    stop_loss_tick_size: float = 0.05
    # Trading Hours (IST)
    session_open_ist: str = '09:15'
    session_close_ist: str = '15:00'
    # Execution Permissions (SAFE DEFAULTS: PAPER ONLY)
    paper_trading_enabled: bool = True
    live_trading_enabled: bool = False
    auto_promote_models: bool = False
    allowed_exchange: str = 'NSE'
    universe_name: str = 'NIFTY_50'

    def validate(self) -> None:
        float_fields = (
            'starting_capital_inr', 'margin_per_trade_inr', 'max_leverage',
            'max_margin_utilization_pct', 'max_stock_exposure_pct',
            'max_sector_exposure_pct', 'max_portfolio_exposure_pct',
            'max_risk_per_trade_pct', 'soft_daily_loss_alert_pct',
            'max_daily_loss_pct', 'min_risk_reward_ratio',
            'breakeven_activation_pct', 'atr_trail_multiplier',
            'stop_loss_tick_size',
        )
        for fname in float_fields:
            if not math.isfinite(getattr(self, fname)):
                raise ValueError(f'{fname} must be a finite number')
        if self.starting_capital_inr <= 0 or self.margin_per_trade_inr <= 0:
            raise ValueError('Capital and margin per trade must be positive')
        if not (1.0 <= self.max_leverage <= 5.0):
            raise ValueError('Leverage must be between 1.0x and 5.0x')
        if self.max_simultaneous_positions < 1 or self.max_positions_per_stock < 1:
            raise ValueError('Position limits must be >= 1')
        if not (0.1 <= self.max_daily_loss_pct <= 10.0):
            raise ValueError('Daily loss limit must be between 0.1% and 10.0%')
        if self.max_risk_per_trade_pct > self.max_daily_loss_pct:
            raise ValueError('Per-trade risk cannot exceed daily loss limit')
        if self.live_trading_enabled:
            raise ValueError('Live trading cannot be enabled without verified Zerodha broker adapter')

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class PlatformConfigService:
    """In-memory versioned config holder with validation & audit trail."""

    def __init__(self) -> None:
        self._current = AuthoritativeTradingConfig()
        self._current.validate()
        self._history: list[dict[str, Any]] = [{
            'version': self._current.config_version,
            'timestamp_utc': datetime.now(timezone.utc).isoformat(),
            'actor': 'system_init',
            'changes': {},
        }]

    def get(self) -> AuthoritativeTradingConfig:
        return self._current

    def as_dict(self) -> dict[str, Any]:
        return self._current.to_dict()

    def get_history(self) -> list[dict[str, Any]]:
        return deepcopy(self._history)

    def update(self, updates: dict[str, Any], actor: str = 'human_operator') -> AuthoritativeTradingConfig:
        actor_norm = str(actor or '').strip().lower()
        if actor_norm not in ('human_operator', 'admin'):
            raise PermissionError('Only human_operator or admin can modify platform configuration')
        base = self._current.to_dict()
        applied: dict[str, Any] = {}
        for k, v in updates.items():
            if k not in base or k == 'config_version':
                continue
            cur = base[k]
            if isinstance(cur, bool):
                if isinstance(v, str):
                    v_low = v.strip().lower()
                    if v_low in ('false', '0', 'no', 'off', ''):
                        base[k] = False
                    elif v_low in ('true', '1', 'yes', 'on'):
                        base[k] = True
                    else:
                        raise ValueError(f'Invalid boolean value for {k}: {v!r}')
                else:
                    base[k] = bool(v)
            elif isinstance(cur, int):
                base[k] = int(v)
            elif isinstance(cur, float):
                base[k] = float(v)
            else:
                base[k] = str(v)
            applied[k] = base[k]

        candidate = AuthoritativeTradingConfig(**base)
        candidate.validate()
        self._current = candidate
        self._history.append({
            'version': candidate.config_version,
            'timestamp_utc': datetime.now(timezone.utc).isoformat(),
            'actor': actor,
            'changes': applied,
        })
        return self._current


platform_config = PlatformConfigService()
