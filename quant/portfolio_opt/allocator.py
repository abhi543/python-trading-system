"""
Portfolio Construction & Capital Allocation Engine (Phase 19).

Compares 4 simple, transparent baselines:
- equal_weight
- risk_weighted (by opportunity quality)
- correlation_aware (caps total allocation & avoids over-concentration)
- conservative_preservation (holds extra cash buffer in uncertain/practice mode)

Always comfortable returning NO_ALLOCATION and leaving capital unused.
"""
from __future__ import annotations

import math
from typing import Any

from app.services.platform_config import platform_config


def allocate_portfolio_capital(
    ranked_opportunities: list[dict[str, Any]],
    *,
    available_capital_inr: float | None = None,
    open_positions_count: int = 0,
    reserved_capital_inr: float = 0.0,
    regime_label: str = 'UNCERTAIN',
    method: str = 'conservative_preservation',
) -> dict[str, Any]:
    cfg = platform_config.get()
    total_cap = float(cfg.starting_capital_inr)
    avail = float(available_capital_inr) if available_capital_inr is not None else total_cap
    effective_avail = max(0.0, avail - max(0.0, reserved_capital_inr))
    slots_left = max(0, cfg.max_simultaneous_positions - int(open_positions_count))

    eligible = [o for o in ranked_opportunities if o.get('status') == 'ELIGIBLE']
    if not eligible or effective_avail <= 0 or slots_left <= 0:
        reason = (
            'No eligible cost-clearing opportunities' if not eligible
            else ('No open position slots remaining' if slots_left <= 0 else 'No unreserved capital available')
        )
        return {
            'status': 'NO_ALLOCATION',
            'method': method,
            'allocation_mode': 'SHADOW',
            'total_capital_inr': round(total_cap, 2),
            'available_capital_inr': round(avail, 2),
            'reserved_capital_inr': round(reserved_capital_inr, 2),
            'allocated_capital_inr': 0.0,
            'unallocated_capital_inr': round(effective_avail, 2),
            'capital_utilization_pct': 0.0,
            'unused_capital_reason': reason,
            'allocations': [],
            'can_exceed_phase17_limits': False,
        }

    selected = eligible[:slots_left]
    # Margin budget cap (never exceed Phase 13 max_margin_utilization_pct)
    max_deploy = total_cap * (cfg.max_margin_utilization_pct / 100.0)
    regime_scale = 0.60 if regime_label.upper() in ('TRANSITION', 'UNCERTAIN', 'HIGH_VOLATILITY') else 1.0
    if method == 'conservative_preservation':
        method_scale = 0.50 * regime_scale  # keeps >=50% cash buffer in practice/shadow mode
    elif method == 'correlation_aware':
        method_scale = 0.70 * regime_scale
    else:
        method_scale = 0.80 * regime_scale

    deploy_budget = min(effective_avail, max_deploy * method_scale)
    per_stock_cap = min(
        float(cfg.margin_per_trade_inr),
        total_cap * (cfg.max_stock_exposure_pct / 100.0) / max(cfg.max_leverage, 1.0),
    )

    def _opp_score(o: dict[str, Any]) -> float:
        raw = o.get('opportunity_score')
        if raw is None:
            return 1.0
        try:
            val = float(raw)
        except (TypeError, ValueError):
            return 1.0
        return max(1.0, val) if math.isfinite(val) else 1.0

    if method in ('risk_weighted', 'correlation_aware', 'conservative_preservation'):
        total_score = sum(_opp_score(o) for o in selected)
        raw_weights = [_opp_score(o) / total_score for o in selected]
    else:
        raw_weights = [1.0 / len(selected)] * len(selected)

    allocations = []
    allocated_total = 0.0
    for opp, w in zip(selected, raw_weights):
        margin_alloc = round(min(deploy_budget * w, per_stock_cap), 2)
        if margin_alloc <= 0:
            continue
        allocated_total += margin_alloc
        allocations.append({
            'symbol': opp['symbol'],
            'horizon': opp['horizon'],
            'decision': opp['decision'],
            'opportunity_score': opp['opportunity_score'],
            'recommended_margin_inr': margin_alloc,
            'max_notional_at_5x_inr': round(margin_alloc * cfg.max_leverage, 2),
            'weight_pct': round(w * 100.0, 2),
            'expected_net_move_pct': opp['expected_net_move_pct'],
            'status': 'SHADOW_RECOMMENDATION',
        })

    unalloc = round(max(0.0, effective_avail - allocated_total), 2)
    util_pct = round((allocated_total / total_cap) * 100.0, 2) if total_cap > 0 else 0.0
    unused_reason = (
        f'Conservative cap ({method}, regime={regime_label}) and ₹{cfg.margin_per_trade_inr:.0f}/trade rule '
        f'preserved ₹{unalloc:.2f} in cash.'
    )

    return {
        'status': 'ALLOCATION_PROPOSED' if allocations else 'NO_ALLOCATION',
        'method': method,
        'allocation_mode': 'SHADOW',
        'total_capital_inr': round(total_cap, 2),
        'available_capital_inr': round(avail, 2),
        'reserved_capital_inr': round(reserved_capital_inr, 2),
        'allocated_capital_inr': round(allocated_total, 2),
        'unallocated_capital_inr': unalloc,
        'capital_utilization_pct': util_pct,
        'unused_capital_reason': unused_reason,
        'slots_used': len(allocations),
        'slots_total': cfg.max_simultaneous_positions,
        'allocations': allocations,
        'can_exceed_phase17_limits': False,
        'live_trading_enabled': False,
    }
