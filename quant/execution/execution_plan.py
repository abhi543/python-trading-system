"""Unified Execution Plan Builder (Phase 11) — buy-side, sell-side & round-trip Indian cost breakdown."""
from typing import Any
from quant.execution.entry_timing import evaluate_entry_timing
from quant.execution.execution_score import compute_execution_quality_score
from quant.execution.liquidity_slippage import assess_liquidity, estimate_slippage
from quant.execution.strategies import compare_execution_strategies
from quant.models.config import IntradayCostConfig


def build_execution_plan(
    symbol: str,
    direction: str,
    current_price: float,
    proposed_entry: float,
    stop_loss: float,
    approved_quantity: int,
    bar_volume: float | None = None,
    volatility_pct: float = 0.004,
    volume_confirmed: bool = True,
    strategy: str = 'LIMIT',
    cost_config: IntradayCostConfig | None = None,
) -> dict[str, Any]:
    cc = cost_config or IntradayCostConfig()
    rt_pct = cc.round_trip_cost_pct()
    buy_fee_pct = cc.brokerage_pct_per_leg + cc.exchange_txn_pct_per_leg + cc.sebi_pct_per_leg + cc.stamp_duty_buy_pct
    sell_fee_pct = cc.brokerage_pct_per_leg + cc.exchange_txn_pct_per_leg + cc.sebi_pct_per_leg + cc.stt_sell_pct
    gst_pct = 2.0 * (cc.brokerage_pct_per_leg + cc.exchange_txn_pct_per_leg + cc.sebi_pct_per_leg) * cc.gst_rate

    timing = evaluate_entry_timing(current_price, proposed_entry, stop_loss, direction=direction, volume_confirmed=volume_confirmed)
    liq = assess_liquidity(approved_quantity, recent_bar_volume=bar_volume, avg_bar_volume=bar_volume)
    slip = estimate_slippage(current_price, approved_quantity, direction=direction, volatility_pct=volatility_pct, bar_volume=bar_volume, strategy=strategy)
    score = compute_execution_quality_score(timing['decision'], liq['classification'], slip['estimated_slippage_pct'], rt_pct * 100.0)
    comparisons = compare_execution_strategies(current_price, approved_quantity, direction=direction)

    notional = current_price * max(0, approved_quantity)
    costs = {
        'buy_side_rs': round(notional * buy_fee_pct, 2),
        'sell_side_rs': round(notional * sell_fee_pct, 2),
        'gst_rs': round(notional * gst_pct, 2),
        'estimated_slippage_rs': slip['estimated_slippage_cost_rs'],
        'round_trip_total_rs': round(notional * rt_pct + slip['estimated_slippage_cost_rs'], 2),
        'round_trip_cost_pct': round(rt_pct * 100.0, 4),
    }

    return {
        'symbol': symbol.upper(),
        'direction': direction.upper(),
        'approved_quantity': int(max(0, approved_quantity)),
        'timing': timing,
        'liquidity': liq,
        'slippage': slip,
        'execution_score': score,
        'costs': costs,
        'strategy_comparison': comparisons,
        'simulated': True,
    }
