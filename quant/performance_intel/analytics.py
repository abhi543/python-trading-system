"""Centralized Realized Performance, Risk & Cost Analytics (Phase 21)."""
from __future__ import annotations

import math
from typing import Any
import numpy as np


def compute_performance_metrics(trades: list[dict[str, Any]] | None) -> dict[str, Any]:
    """
    Compute gross vs net profitability, win rate, profit factor, expectancy,
    max drawdown, recovery factor, and streaks from REAL closed trades only.
    """
    closed = [t for t in (trades or []) if str(t.get('status', 'CLOSED')).upper() == 'CLOSED']
    n = len(closed)
    if n == 0:
        return {
            'total_trades': 0,
            'status': 'INSUFFICIENT_DATA',
            'gross_pnl_inr': 0.0,
            'total_costs_inr': 0.0,
            'net_pnl_inr': 0.0,
            'win_rate_pct': 0.0,
            'loss_rate_pct': 0.0,
            'profit_factor': 0.0,
            'avg_win_inr': 0.0,
            'avg_loss_inr': 0.0,
            'expectancy_per_trade_inr': 0.0,
            'max_drawdown_inr': 0.0,
            'recovery_factor': 0.0,
            'max_consecutive_wins': 0,
            'max_consecutive_losses': 0,
            'sufficient_sample': False,
            'note': 'No closed trades recorded yet (never fabricated).',
        }

    def _safe_float(val: Any, default: float = 0.0) -> float:
        if val is None:
            return default
        try:
            f = float(val)
        except (TypeError, ValueError):
            return default
        return f if math.isfinite(f) else default

    gross_list = []
    cost_list = []
    net_list = []
    for t in closed:
        g = _safe_float(t.get('gross_pnl', t.get('pnl', 0.0)), 0.0)
        c = _safe_float(t.get('charges', t.get('fees', 0.0)), 0.0)
        raw_net = t.get('net_pnl')
        net = _safe_float(raw_net, g - c) if raw_net is not None else (g - c)
        gross_list.append(g)
        cost_list.append(c)
        net_list.append(net)

    arr = np.array(net_list, dtype=float)
    wins = arr[arr > 0]
    losses = arr[arr < 0]

    gross_profit = float(wins.sum()) if len(wins) else 0.0
    gross_loss = float(abs(losses.sum())) if len(losses) else 0.0
    pf = (gross_profit / gross_loss) if gross_loss > 0 else (99.99 if gross_profit > 0 else 0.0)

    # Equity curve drawdown (realized net P&L)
    equity = np.cumsum(arr)
    peaks = np.maximum.accumulate(np.insert(equity, 0, 0.0))[1:]
    dds = peaks - equity
    max_dd = float(dds.max()) if len(dds) else 0.0
    net_total = float(arr.sum())
    recovery = (net_total / max_dd) if max_dd > 0 else 0.0

    # Consecutive streaks
    max_cw = max_cl = cw = cl = 0
    for x in arr:
        if x > 0:
            cw += 1
            cl = 0
            max_cw = max(max_cw, cw)
        elif x < 0:
            cl += 1
            cw = 0
            max_cl = max(max_cl, cl)
        else:
            cw = cl = 0

    return {
        'total_trades': n,
        'status': 'EVALUATED' if n >= 20 else 'PRELIMINARY_SMALL_SAMPLE',
        'gross_pnl_inr': round(sum(gross_list), 2),
        'total_costs_inr': round(sum(cost_list), 2),
        'net_pnl_inr': round(net_total, 2),
        'win_rate_pct': round((len(wins) / n) * 100.0, 2),
        'loss_rate_pct': round((len(losses) / n) * 100.0, 2),
        'profit_factor': round(pf, 3),
        'avg_win_inr': round(float(wins.mean()), 2) if len(wins) else 0.0,
        'avg_loss_inr': round(float(losses.mean()), 2) if len(losses) else 0.0,
        'expectancy_per_trade_inr': round(float(arr.mean()), 2),
        'max_drawdown_inr': round(max_dd, 2),
        'recovery_factor': round(recovery, 3),
        'max_consecutive_wins': max_cw,
        'max_consecutive_losses': max_cl,
        'sufficient_sample': n >= 20,
    }
