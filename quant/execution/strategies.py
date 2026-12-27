"""
Execution Strategy Simulator (Phase 11): Market, Limit, Passive, Staggered.
HARD RULES:
  - Limit orders DO NOT fill merely because candle touches the limit price;
    price must PENETRATE past the limit by a configurable buffer.
  - Staggered total executed quantity NEVER exceeds Phase 10 approved quantity.
"""
from typing import Any


def simulate_limit_fill(
    side: str,
    limit_price: float,
    quantity: int,
    bar_low: float,
    bar_high: float,
    penetration_buffer_pct: float = 0.0005,
) -> dict[str, Any]:
    is_buy = side.upper() in ('BUY', 'LONG')
    if is_buy:
        req = limit_price * (1.0 - penetration_buffer_pct)
        filled = bar_low <= req
    else:
        req = limit_price * (1.0 + penetration_buffer_pct)
        filled = bar_high >= req

    return {
        'order_type': 'LIMIT',
        'status': 'FILLED_SIMULATED' if filled else 'UNFILLED',
        'filled_quantity': int(quantity) if filled else 0,
        'fill_price': round(limit_price, 2) if filled else None,
        'assumption': f'Requires {penetration_buffer_pct*100:.3f}% penetration past limit (touch != fill)',
    }


def build_staggered_slices(approved_quantity: int, slices: int = 3) -> list[int]:
    """Split approved quantity into whole-share slices without EVER exceeding approved_quantity."""
    q = max(0, int(approved_quantity))
    if q == 0:
        return []
    k = max(1, min(int(slices), q))
    base, rem = divmod(q, k)
    parts = [base + (1 if i < rem else 0) for i in range(k)]
    assert sum(parts) == q
    return parts


def compare_execution_strategies(
    price: float,
    approved_quantity: int,
    direction: str = 'LONG',
) -> list[dict[str, Any]]:
    is_long = direction.upper() in ('LONG', 'BUY', 'UP')
    sign = 1.0 if is_long else -1.0
    slices = build_staggered_slices(approved_quantity, 3)
    return [
        {
            'strategy': 'MARKET',
            'estimated_price': round(price * (1.0 + sign * 0.0005), 2),
            'miss_risk': 'LOW',
            'slippage_profile': 'HIGHEST',
            'note': 'Immediate fill assumed with simulated spread + slippage',
        },
        {
            'strategy': 'LIMIT',
            'estimated_price': round(price * (1.0 - sign * 0.0010), 2),
            'miss_risk': 'MODERATE',
            'slippage_profile': 'LOW',
            'note': 'Fills only if price penetrates limit buffer (touch != fill)',
        },
        {
            'strategy': 'PASSIVE',
            'estimated_price': round(price * (1.0 - sign * 0.0020), 2),
            'miss_risk': 'HIGH',
            'slippage_profile': 'LOWEST',
            'note': 'Waits for pullback; higher chance of missing breakout',
        },
        {
            'strategy': 'STAGGERED',
            'estimated_price': round(price * (1.0 + sign * 0.0002), 2),
            'miss_risk': 'LOW_MODERATE',
            'slippage_profile': 'MODERATE',
            'note': f'Splits {approved_quantity} shares into slices {slices} (never exceeds approved qty)',
        },
    ]
