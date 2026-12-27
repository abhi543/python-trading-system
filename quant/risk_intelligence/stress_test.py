"""
Synthetic Portfolio Stress Testing & Scenario Analysis (Phase 17).

All outputs are explicitly labeled `SYNTHETIC_SIMULATION` — NOT guaranteed max losses.
"""
from __future__ import annotations

from typing import Any


SCENARIOS: tuple[dict[str, Any], ...] = (
    {'id': 'NIFTY_CRASH_3PCT', 'name': 'Sudden Nifty Decline (-3%)', 'shock_pct': -3.0, 'slippage_mult': 1.5},
    {'id': 'NIFTY_CRASH_5PCT', 'name': 'Severe Nifty Decline (-5%)', 'shock_pct': -5.0, 'slippage_mult': 2.5},
    {'id': 'NIFTY_RALLY_3PCT', 'name': 'Sudden Nifty Rally (+3%)', 'shock_pct': 3.0, 'slippage_mult': 1.5},
    {'id': 'SECTOR_SELLOFF_4PCT', 'name': 'Sector-Wide Selloff (-4%)', 'shock_pct': -4.0, 'slippage_mult': 2.0},
    {'id': 'GAP_DOWN_2PCT', 'name': 'Overnight Gap Down (-2%)', 'shock_pct': -2.0, 'slippage_mult': 2.0},
    {'id': 'SLIPPAGE_SHOCK_3X', 'name': 'Liquidity / Slippage Shock (3x)', 'shock_pct': -0.8, 'slippage_mult': 3.0},
    {'id': 'VOLATILITY_SPIKE', 'name': 'Volatility Spike (2.5x ATR)', 'shock_pct': -2.5, 'slippage_mult': 2.0},
    {'id': 'BROKER_OUTAGE', 'name': 'Broker Connectivity Failure', 'shock_pct': -1.5, 'slippage_mult': 3.0},
)


def run_portfolio_stress_tests(portfolio_snapshot: dict[str, Any]) -> dict[str, Any]:
    long_exp = float(portfolio_snapshot.get('long_exposure_inr', 0.0) or 0.0)
    short_exp = float(portfolio_snapshot.get('short_exposure_inr', 0.0) or 0.0)
    gross_exp = long_exp + short_exp
    daily_limit = float(portfolio_snapshot.get('daily_loss_limit_inr', 600.0) or 600.0)

    results = []
    for sc in SCENARIOS:
        shock = sc['shock_pct'] / 100.0
        # Longs lose on negative shock; shorts gain on negative shock (stress ignores imperfect hedge)
        est_pnl = (long_exp * shock) - (short_exp * shock) - (gross_exp * 0.0005 * sc['slippage_mult'])
        breaches = est_pnl < -daily_limit
        results.append({
            'scenario_id': sc['id'],
            'name': sc['name'],
            'simulation_type': 'SYNTHETIC_SIMULATION',
            'shock_pct': sc['shock_pct'],
            'slippage_multiplier': sc['slippage_mult'],
            'estimated_portfolio_pnl_inr': round(est_pnl, 2),
            'breaches_daily_loss_limit': breaches,
        })

    return {
        'simulation_type': 'SYNTHETIC_SIMULATION',
        'note': 'Simulated stress estimates only — NOT guaranteed maximum losses.',
        'gross_exposure_tested_inr': round(gross_exp, 2),
        'daily_loss_limit_inr': round(daily_limit, 2),
        'scenarios': results,
    }
