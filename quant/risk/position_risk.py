"""
Transparent Position-Risk Calculator (Phase 7).
Computes position value, gross & net potential loss/gain, realistic NSE intraday costs,
risk/reward ratio, capital allocation %, and clear risk warnings.
Never claims risk can be eliminated.
"""
from typing import Any
from quant.models.config import IntradayCostConfig


def calculate_position_risk(
    entry_price: float,
    quantity: int,
    stop_loss: float,
    target_price: float,
    capital: float,
    cost_config: IntradayCostConfig | None = None,
) -> dict[str, Any]:
    if entry_price <= 0 or quantity <= 0 or stop_loss <= 0 or target_price <= 0 or capital <= 0:
        raise ValueError('All inputs must be positive numbers')

    cc = cost_config or IntradayCostConfig()
    rt_cost_pct = cc.round_trip_cost_pct()

    side = 'LONG' if target_price >= entry_price else 'SHORT'
    pos_value = entry_price * quantity
    alloc_pct = (pos_value / capital) * 100.0
    est_costs = pos_value * rt_cost_pct

    if side == 'LONG':
        gross_risk = max(0.0, (entry_price - stop_loss) * quantity)
        gross_reward = max(0.0, (target_price - entry_price) * quantity)
    else:
        gross_risk = max(0.0, (stop_loss - entry_price) * quantity)
        gross_reward = max(0.0, (entry_price - target_price) * quantity)

    net_risk = gross_risk + est_costs
    net_reward = gross_reward - est_costs
    risk_pct_capital = (net_risk / capital) * 100.0
    rr_ratio = (net_reward / net_risk) if net_risk > 0 else 0.0

    warnings: list[str] = []
    if alloc_pct > 25.0:
        warnings.append(f'High concentration: position uses {alloc_pct:.1f}% of capital (>25%).')
    if risk_pct_capital > 2.0:
        warnings.append(f'Elevated loss risk: stop-loss loss is {risk_pct_capital:.2f}% of capital (>2%).')
    if rr_ratio < 1.5:
        warnings.append(f'Weak net risk/reward ({rr_ratio:.2f}:1) after estimated NSE intraday charges.')
    if net_reward <= 0:
        warnings.append('Target move does not cover estimated brokerage, taxes, and slippage.')

    return {
        'side': side,
        'entry_price': round(entry_price, 2),
        'quantity': int(quantity),
        'stop_loss': round(stop_loss, 2),
        'target_price': round(target_price, 2),
        'capital': round(capital, 2),
        'position_value': round(pos_value, 2),
        'capital_allocation_pct': round(alloc_pct, 2),
        'estimated_costs': round(est_costs, 2),
        'round_trip_cost_pct': round(rt_cost_pct * 100.0, 4),
        'gross_risk': round(gross_risk, 2),
        'gross_reward': round(gross_reward, 2),
        'net_risk': round(net_risk, 2),
        'net_reward': round(net_reward, 2),
        'risk_pct_of_capital': round(risk_pct_capital, 2),
        'risk_reward_ratio': round(rr_ratio, 2),
        'warnings': warnings,
        'hypothetical': True,
    }
