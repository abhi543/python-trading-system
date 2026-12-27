"""
Strategy Robustness & Monte Carlo Stress Tester (Phase 12).
Explicitly labels all outputs as SIMULATED stress tests.
"""
from typing import Any
import numpy as np


def stress_test_strategy(
    net_pnls: list[float],
    extra_cost_per_trade: float = 15.0,
    starting_capital: float = 20000.0,
    n_bootstrap: int = 200,
    seed: int = 42,
) -> dict[str, Any]:
    if not net_pnls:
        return {'status': 'INSUFFICIENT_DATA', 'simulated': True}

    arr = np.asarray(net_pnls, dtype=float)
    stressed = arr - abs(extra_cost_per_trade)
    fragile = bool(arr.sum() > 0 and stressed.sum() <= 0)

    rng = np.random.default_rng(seed)
    max_dds = []
    final_nets = []
    n = len(arr)
    for _ in range(n_bootstrap):
        sample = rng.choice(arr, size=n, replace=True)
        eq = starting_capital + np.cumsum(sample)
        pk = np.maximum.accumulate(np.insert(eq, 0, starting_capital))[1:]
        dd = np.where(pk > 0, (pk - eq) / pk * 100.0, 0.0)
        max_dds.append(float(dd.max()))
        final_nets.append(float(sample.sum()))

    return {
        'status': 'COMPLETED',
        'simulated': True,
        'base_net_profit': round(float(arr.sum()), 2),
        'stressed_net_profit': round(float(stressed.sum()), 2),
        'extra_cost_per_trade': round(abs(extra_cost_per_trade), 2),
        'fragile_to_costs': fragile,
        'mc_p5_net_profit': round(float(np.quantile(final_nets, 0.05)), 2),
        'mc_median_net_profit': round(float(np.quantile(final_nets, 0.50)), 2),
        'mc_p95_max_drawdown_pct': round(float(np.quantile(max_dds, 0.95)), 2),
    }
