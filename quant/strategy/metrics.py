"""
Strategy Performance Evaluation Metrics (Phase 12).
Computes win rate, profit factor, expectancy, Sharpe, Sortino, Calmar, drawdowns,
consecutive wins/losses, and explicit sample-size reliability status.
"""
from typing import Any
import numpy as np


def evaluate_strategy_metrics(
    net_pnls: list[float],
    starting_capital: float = 20000.0,
    min_samples: int = 30,
) -> dict[str, Any]:
    n = len(net_pnls)
    if n == 0:
        return {'total_trades': 0, 'status': 'INSUFFICIENT_DATA', 'win_rate': 0.0, 'net_profit': 0.0, 'profit_factor': 0.0, 'expectancy': 0.0, 'max_drawdown_pct': 0.0, 'sharpe': 0.0, 'sortino': 0.0, 'calmar': 0.0}

    arr = np.asarray(net_pnls, dtype=float)
    wins = arr[arr > 0]
    losses = arr[arr < 0]
    gross_win = float(wins.sum()) if len(wins) else 0.0
    gross_loss = float(abs(losses.sum())) if len(losses) else 0.0
    net_profit = float(arr.sum())
    pf = (gross_win / gross_loss) if gross_loss > 0 else 0.0
    expectancy = float(arr.mean())

    # Equity curve & drawdown
    equity = starting_capital + np.cumsum(arr)
    peak = np.maximum.accumulate(np.insert(equity, 0, starting_capital))[1:]
    dd_pct = np.where(peak > 0, (peak - equity) / peak * 100.0, 0.0)
    max_dd = float(dd_pct.max()) if len(dd_pct) else 0.0
    avg_dd = float(dd_pct.mean()) if len(dd_pct) else 0.0

    # Per-trade return ratios
    rets = arr / max(starting_capital, 1.0)
    std = float(rets.std(ddof=1)) if n > 1 else 0.0
    downside = rets[rets < 0]
    d_std = float(downside.std(ddof=1)) if len(downside) > 1 else 0.0
    sharpe = (float(rets.mean()) / std * np.sqrt(n)) if std > 0 else 0.0
    sortino = (float(rets.mean()) / d_std * np.sqrt(n)) if d_std > 0 else 0.0
    total_ret_pct = (net_profit / max(starting_capital, 1.0)) * 100.0
    calmar = (total_ret_pct / max_dd) if max_dd > 0 else 0.0

    # Max consecutive wins / losses
    max_cw = max_cl = cw = cl = 0
    for v in arr:
        if v > 0:
            cw += 1
            cl = 0
        elif v < 0:
            cl += 1
            cw = 0
        else:
            cw = cl = 0
        max_cw = max(max_cw, cw)
        max_cl = max(max_cl, cl)

    return {
        'total_trades': n,
        'winning_trades': int(len(wins)),
        'losing_trades': int(len(losses)),
        'win_rate': round(float(len(wins) / n), 4),
        'avg_win': round(float(wins.mean()), 2) if len(wins) else 0.0,
        'avg_loss': round(float(losses.mean()), 2) if len(losses) else 0.0,
        'gross_profit': round(gross_win, 2),
        'gross_loss': round(gross_loss, 2),
        'net_profit': round(net_profit, 2),
        'profit_factor': round(pf, 3),
        'expectancy': round(expectancy, 2),
        'max_drawdown_pct': round(max_dd, 2),
        'avg_drawdown_pct': round(avg_dd, 2),
        'sharpe': round(float(sharpe), 3),
        'sortino': round(float(sortino), 3),
        'calmar': round(float(calmar), 3),
        'max_consecutive_wins': int(max_cw),
        'max_consecutive_losses': int(max_cl),
        'status': 'SUFFICIENT' if n >= min_samples else 'INSUFFICIENT_DATA',
    }
