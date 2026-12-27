"""Intelligent order-type selection & adverse slippage accounting (Phase 18)."""
from __future__ import annotations

from typing import Any


def select_order_type(
    *,
    spread_pct: float | None = None,
    volatility_state: str = 'NORMAL_VOLATILITY',
    relative_volume: float = 1.0,
    urgency: str = 'NORMAL',
    qty: int = 1,
    avg_bar_volume: float | None = None,
) -> dict[str, Any]:
    """
    Transparent rule-based order type selector (does not blindly favor MARKET or LIMIT).
    """
    reasons: list[str] = []
    if spread_pct is None:
        return {
            'order_type': 'LIMIT',
            'execution_method': 'LIMIT_EXECUTION',
            'reasons': ['Bid-ask spread unavailable (delayed Yahoo feed): defaulting conservatively to LIMIT'],
            'experimental_algo': False,
        }

    large_order = (avg_bar_volume is not None and avg_bar_volume > 0 and qty > avg_bar_volume * 0.05)
    if large_order:
        reasons.append('Order size > 5% of recent bar volume: controlled slicing recommended')
        return {
            'order_type': 'LIMIT',
            'execution_method': 'CONTROLLED_SLICING',
            'reasons': reasons,
            'experimental_algo': False,
        }

    if spread_pct <= 0.05 and relative_volume >= 1.2 and urgency.upper() == 'HIGH':
        reasons.append(f'Tight spread ({spread_pct:.3f}%), liquid volume ({relative_volume:.2f}x), high urgency')
        return {
            'order_type': 'MARKET',
            'execution_method': 'DIRECT_EXECUTION',
            'reasons': reasons,
            'experimental_algo': False,
        }

    if spread_pct >= 0.15 or volatility_state.upper() == 'HIGH_VOLATILITY':
        reasons.append(f'Wide spread ({spread_pct:.3f}%) or {volatility_state}: limit order reduces adverse slippage')
        return {
            'order_type': 'LIMIT',
            'execution_method': 'LIMIT_EXECUTION',
            'reasons': reasons,
            'experimental_algo': False,
        }

    reasons.append('Balanced spread/liquidity: passive LIMIT entry with configurable cancel/replace')
    return {
        'order_type': 'LIMIT',
        'execution_method': 'LIMIT_EXECUTION',
        'reasons': reasons,
        'experimental_algo': False,
    }


def compute_slippage(
    *,
    side: str,
    reference_price: float,
    avg_fill_price: float,
    qty: int,
) -> dict[str, Any]:
    """
    Separate ADVERSE slippage from FAVORABLE price improvement.
    Positive `adverse_slippage_inr` = worse fill than reference.
    """
    if reference_price <= 0 or qty <= 0:
        return {'adverse_slippage_abs': 0.0, 'adverse_slippage_pct': 0.0, 'adverse_slippage_inr': 0.0, 'price_improvement_inr': 0.0}

    s = side.upper()
    diff = (avg_fill_price - reference_price) if s in ('BUY', 'LONG') else (reference_price - avg_fill_price)
    adv_abs = max(0.0, diff)
    imp_abs = max(0.0, -diff)
    return {
        'adverse_slippage_abs': round(adv_abs, 4),
        'adverse_slippage_pct': round((adv_abs / reference_price) * 100.0, 4),
        'adverse_slippage_inr': round(adv_abs * qty, 2),
        'price_improvement_inr': round(imp_abs * qty, 2),
    }
