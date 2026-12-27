"""Strategy Performance Classification & Regime Guardrails (Phase 21)."""
from __future__ import annotations

from collections import defaultdict
from typing import Any

from quant.performance_intel.analytics import compute_performance_metrics


def classify_strategies(
    trades: list[dict[str, Any]] | None,
    *,
    min_trades: int = 20,
) -> dict[str, Any]:
    """Group closed trades by strategy and classify conservatively."""
    by_strat: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for t in (trades or []):
        s = str(t.get('strategy_name', t.get('strategy', 'ALPHA')) or 'ALPHA')
        by_strat[s].append(t)

    out: dict[str, Any] = {}
    for strat, tlist in sorted(by_strat.items()):
        m = compute_performance_metrics(tlist)
        n = m['total_trades']
        if n < min_trades:
            cls = 'INSUFFICIENT_DATA'
        elif m['max_drawdown_inr'] > max(100.0, abs(m['net_pnl_inr']) * 1.5) and m['net_pnl_inr'] < 0:
            cls = 'HIGH_RISK_PERFORMER'
        elif m['profit_factor'] >= 1.5 and m['net_pnl_inr'] > 0:
            cls = 'STRONG_PERFORMER'
        elif m['profit_factor'] >= 1.1 and m['net_pnl_inr'] > 0:
            cls = 'CONSISTENT_PERFORMER'
        else:
            cls = 'UNDERPERFORMER'
        out[strat] = {'classification': cls, 'metrics': m}
    return out
