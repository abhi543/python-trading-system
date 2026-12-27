"""
Intelligent Entry, Stop-Loss/Invalidation & Target Zone Calculator (Phase 9).
Analytical levels bounded by ATR and forecast quantiles — NEVER executable broker orders.
"""
from typing import Any
from quant.models.config import IntradayCostConfig


def compute_analytical_levels(
    price: float,
    direction: str,
    atr_pct: float = 0.006,
    q10_return: float = -0.006,
    q50_return: float = 0.004,
    q90_return: float = 0.010,
    cost_config: IntradayCostConfig | None = None,
) -> dict[str, Any]:
    if price <= 0:
        raise ValueError('Reference price must be positive')

    rt_cost = (cost_config or IntradayCostConfig()).round_trip_cost_pct()
    atr = max(price * max(atr_pct, 0.002), price * 0.002)
    is_bull = direction.upper() in ('UP', 'BUY_CANDIDATE', 'STRONG_BUY_CANDIDATE')

    if is_bull:
        entry_low = price - 0.25 * atr
        entry_high = price + 0.10 * atr
        stop = price - 1.25 * atr
        t1 = price * (1.0 + max(abs(q50_return), 0.003))
        t2 = price * (1.0 + max(q90_return, abs(q50_return) * 1.5))
        risk = max(price - stop, 1e-6)
        reward = max(t1 - price, 0.0)
    else:
        entry_low = price - 0.10 * atr
        entry_high = price + 0.25 * atr
        stop = price + 1.25 * atr
        t1 = price * (1.0 - max(abs(q50_return), 0.003))
        t2 = price * (1.0 - max(abs(q10_return), abs(q50_return) * 1.5))
        risk = max(stop - price, 1e-6)
        reward = max(price - t1, 0.0)

    est_cost_rs = price * rt_cost
    net_rr = max(0.0, reward - est_cost_rs) / (risk + est_cost_rs)
    entry_state = 'AWAITING_CONFIRMATION' if net_rr >= 1.2 else 'NO_LONGER_VALID'

    return {
        'direction': 'BULLISH' if is_bull else 'BEARISH',
        'entry_zone': [round(entry_low, 2), round(entry_high, 2)],
        'invalidation_stop': round(stop, 2),
        'target_1': round(t1, 2),
        'target_2': round(t2, 2),
        'net_reward_to_risk': round(float(net_rr), 2),
        'estimated_cost_per_share': round(est_cost_rs, 2),
        'entry_state': entry_state,
        'analytical_only': True,
    }
