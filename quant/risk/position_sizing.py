"""
Intelligent Position Sizing Engine (Phase 10).
Whole-share floor rounding respecting risk %, available capital, stock/portfolio exposure,
and NSE intraday transaction costs. Rejects if even 1 share violates the risk limit.
"""
import math
from typing import Any

from quant.models.config import IntradayCostConfig
from quant.risk.profile import RiskProfile


def calculate_intelligent_position_size(
    entry_price: float,
    stop_loss: float,
    available_capital: float,
    profile: RiskProfile | None = None,
    existing_portfolio_exposure: float = 0.0,
    existing_stock_exposure: float = 0.0,
    cost_config: IntradayCostConfig | None = None,
) -> dict[str, Any]:
    prof = profile or RiskProfile(total_capital=available_capital)
    rt_cost_pct = (cost_config or IntradayCostConfig()).round_trip_cost_pct()

    if entry_price <= 0 or stop_loss <= 0 or available_capital <= 0:
        return {'quantity': 0, 'eligible': False, 'reason': 'Entry price, stop-loss, and capital must be positive'}

    per_share_risk = abs(entry_price - stop_loss)
    if per_share_risk < 0.05:
        return {'quantity': 0, 'eligible': False, 'reason': 'Stop-loss is too close to entry price (< ₹0.05)'}

    # Include round-trip cost per share in risk budget
    per_share_total_risk = per_share_risk + (entry_price * rt_cost_pct)
    risk_budget_rs = prof.total_capital * (prof.max_risk_per_trade_pct / 100.0)
    qty_by_risk = math.floor(risk_budget_rs / per_share_total_risk)

    # Exposure caps
    max_stock_rs = prof.total_capital * (prof.max_stock_exposure_pct / 100.0) - existing_stock_exposure
    max_port_rs = prof.total_capital * (prof.max_portfolio_exposure_pct / 100.0) - existing_portfolio_exposure
    spendable_rs = max(0.0, min(available_capital, max_stock_rs, max_port_rs))
    qty_by_cap = math.floor(spendable_rs / entry_price)

    final_qty = max(0, min(qty_by_risk, qty_by_cap))
    if final_qty < 1:
        why = 'Minimum 1 share exceeds per-trade risk limit' if qty_by_risk < 1 else 'Exceeds available capital or stock/portfolio exposure limit'
        return {
            'quantity': 0,
            'eligible': False,
            'reason': why,
            'risk_budget_rs': round(risk_budget_rs, 2),
            'qty_by_risk': qty_by_risk,
            'qty_by_cap': qty_by_cap,
        }

    pos_value = final_qty * entry_price
    est_costs = pos_value * rt_cost_pct
    planned_risk_rs = (final_qty * per_share_risk) + est_costs
    return {
        'quantity': int(final_qty),
        'eligible': True,
        'reason': 'Quantity fits risk, capital, and exposure limits',
        'position_value': round(pos_value, 2),
        'estimated_costs': round(est_costs, 2),
        'planned_risk_rs': round(planned_risk_rs, 2),
        'risk_budget_rs': round(risk_budget_rs, 2),
        'qty_by_risk': qty_by_risk,
        'qty_by_cap': qty_by_cap,
    }
