"""Position sizing, stop-loss validation & cost-aware R:R check (Phase 17)."""
from __future__ import annotations

import math
from typing import Any

from app.services.platform_config import platform_config
from quant.models.config import IntradayCostConfig

_RT_COST = IntradayCostConfig().round_trip_cost_pct()


def evaluate_trade_sizing_and_stop(
    *,
    symbol: str,
    side: str,
    entry_price: float,
    stop_loss: float,
    target_price: float,
    requested_qty: int,
    available_capital_inr: float,
    remaining_daily_loss_inr: float,
    size_multiplier: float = 1.0,
) -> dict[str, Any]:
    """Validate stop-loss direction/tick, compute max safe qty & net R:R."""
    cfg = platform_config.get()
    side_u = side.upper()
    issues: list[str] = []

    if entry_price <= 0 or stop_loss <= 0 or target_price <= 0:
        return {
            'symbol': symbol, 'valid': False, 'requested_qty': requested_qty,
            'approved_qty': 0, 'max_allowed_qty': 0,
            'issues': ['Invalid non-positive price/stop/target'],
        }

    # Stop-loss direction validation
    if side_u in ('BUY', 'LONG'):
        if stop_loss >= entry_price:
            issues.append('LONG stop_loss must be strictly below entry_price')
        if target_price <= entry_price:
            issues.append('LONG target_price must be strictly above entry_price')
    else:
        if stop_loss <= entry_price:
            issues.append('SHORT stop_loss must be strictly above entry_price')
        if target_price >= entry_price:
            issues.append('SHORT target_price must be strictly below entry_price')

    # Tick-size alignment (NSE equity tick = Rs 0.05)
    tick = cfg.stop_loss_tick_size
    if abs(round(stop_loss / tick) * tick - stop_loss) > 1e-4:
        issues.append(f'Stop-loss ₹{stop_loss} not aligned to NSE tick size ₹{tick}')

    per_share_risk = abs(entry_price - stop_loss)
    per_share_reward = abs(target_price - entry_price)
    if per_share_risk <= 0 or issues:
        return {
            'symbol': symbol, 'valid': False, 'requested_qty': requested_qty,
            'approved_qty': 0, 'max_allowed_qty': 0, 'issues': issues,
        }

    # Budget constraints (never exceed Phase 13 hard limits)
    mult = max(0.0, min(1.0, float(size_multiplier)))
    max_trade_risk_inr = min(
        cfg.starting_capital_inr * (cfg.max_risk_per_trade_pct / 100.0) * mult,
        max(0.0, remaining_daily_loss_inr),
    )
    per_share_total_risk = per_share_risk + entry_price * _RT_COST
    qty_by_risk = math.floor(max_trade_risk_inr / per_share_total_risk) if per_share_total_risk > 0 else 0
    qty_by_margin = math.floor((available_capital_inr * cfg.max_leverage) / entry_price)
    max_allowed = max(0, min(qty_by_risk, qty_by_margin))
    approved = max(0, min(int(requested_qty), max_allowed))

    est_loss = round(approved * per_share_risk, 2)
    est_gross_reward = round(approved * per_share_reward, 2)
    est_costs = round(approved * entry_price * _RT_COST, 2)
    est_net_reward = round(est_gross_reward - est_costs, 2)
    net_rr = round(est_net_reward / max(est_loss + est_costs, 1e-6), 3) if approved > 0 else 0.0
    if approved > 0 and net_rr < cfg.min_risk_reward_ratio:
        issues.append(f'Net R:R {net_rr:.2f} below minimum {cfg.min_risk_reward_ratio:.2f}')

    return {
        'symbol': symbol,
        'valid': approved > 0 and not issues,
        'requested_qty': int(requested_qty),
        'approved_qty': int(approved),
        'max_allowed_qty': int(max_allowed),
        'estimated_capital_req_inr': round((approved * entry_price) / max(cfg.max_leverage, 1.0), 2),
        'estimated_loss_at_stop_inr': est_loss,
        'estimated_costs_inr': est_costs,
        'estimated_net_reward_inr': est_net_reward,
        'net_risk_reward_ratio': net_rr,
        'size_multiplier_applied': mult,
        'tick_size': tick,
        'issues': issues,
    }
