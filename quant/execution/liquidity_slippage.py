"""
Liquidity Intelligence & Simulated Slippage Estimation Engine (Phase 11).
Honest Yahoo Finance constraint: bid/ask depth is NOT fabricated.
When actual spread/depth is unavailable, explicitly labels estimates as SIMULATED.
"""
from typing import Any


def assess_liquidity(
    order_qty: int,
    recent_bar_volume: float | None = None,
    avg_bar_volume: float | None = None,
    bid_ask_spread_pct: float | None = None,
) -> dict[str, Any]:
    if avg_bar_volume is None or avg_bar_volume <= 0 or order_qty <= 0:
        return {
            'classification': 'INSUFFICIENT_DATA',
            'spread_source': 'UNAVAILABLE' if bid_ask_spread_pct is None else 'OBSERVED',
            'participation_pct': None,
            'warning': 'Missing intraday volume; cannot verify liquidity',
        }

    participation = (order_qty / max(recent_bar_volume or avg_bar_volume, 1.0)) * 100.0
    spread_ok = True if bid_ask_spread_pct is None else bid_ask_spread_pct <= 0.002

    if participation <= 1.0 and avg_bar_volume >= 50000 and spread_ok:
        cls = 'HIGH_LIQUIDITY'
        warn = None
    elif participation <= 5.0 and avg_bar_volume >= 10000 and spread_ok:
        cls = 'ACCEPTABLE_LIQUIDITY'
        warn = None
    else:
        cls = 'LOW_LIQUIDITY'
        warn = f'Order is {participation:.2f}% of bar volume or spread is wide'

    return {
        'classification': cls,
        'spread_source': 'UNAVAILABLE' if bid_ask_spread_pct is None else 'OBSERVED',
        'participation_pct': round(participation, 4),
        'warning': warn,
    }


def estimate_slippage(
    price: float,
    quantity: int,
    direction: str = 'LONG',
    volatility_pct: float = 0.004,
    bar_volume: float | None = None,
    observed_spread_pct: float | None = None,
    strategy: str = 'MARKET',
) -> dict[str, Any]:
    """Conservative slippage model; always marks mode as SIMULATED unless real quotes supplied."""
    is_sim = observed_spread_pct is None
    spread_pct = observed_spread_pct if observed_spread_pct is not None else 0.0004  # 4 bps proxy
    vol_impact = max(0.0, volatility_pct) * 0.08
    size_impact = min(0.0025, (quantity / max(bar_volume, 1.0)) * 0.05) if (bar_volume and bar_volume > 0) else 0.0002

    strat_mult = {'MARKET': 1.0, 'STAGGERED': 0.7, 'LIMIT': 0.2, 'PASSIVE': 0.15}.get(strategy.upper(), 1.0)
    est_slippage_pct = (0.5 * spread_pct + vol_impact + size_impact) * strat_mult
    adverse_pct = est_slippage_pct * 1.5
    sign = 1.0 if direction.upper() in ('LONG', 'BUY', 'UP') else -1.0
    exec_price = price * (1.0 + sign * est_slippage_pct)

    return {
        'mode': 'SIMULATED' if is_sim else 'OBSERVED_SPREAD_PLUS_MODEL',
        'strategy': strategy.upper(),
        'estimated_slippage_pct': round(est_slippage_pct * 100.0, 4),
        'adverse_slippage_pct': round(adverse_pct * 100.0, 4),
        'estimated_exec_price': round(exec_price, 2),
        'estimated_slippage_cost_rs': round(price * quantity * est_slippage_pct, 2),
    }
