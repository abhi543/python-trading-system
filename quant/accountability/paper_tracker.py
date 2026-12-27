"""
Virtual Paper Performance Tracker (Phase 6).
Strictly hypothetical simulation with realistic NSE intraday costs & slippage.
Separates forecast accuracy from hypothetical trading profitability. Zero live orders!
"""
from typing import Any
from quant.models.config import IntradayCostConfig


class PaperPerformanceTracker:
    def __init__(self, starting_capital: float = 20000.0, cost_config: IntradayCostConfig | None = None):
        self.starting_capital = float(starting_capital)
        self.cost_config = cost_config or IntradayCostConfig()
        self.rt_cost = self.cost_config.round_trip_cost_pct()

    def simulate_trade(
        self,
        symbol: str,
        side: str,
        entry_price: float,
        exit_price: float,
        quantity: int,
    ) -> dict[str, Any]:
        if entry_price <= 0 or exit_price <= 0 or quantity <= 0:
            raise ValueError('Prices and quantity must be positive')
        direction = 1.0 if side.upper() in ('LONG', 'BUY', 'UP_CANDIDATE') else -1.0
        gross_pnl = direction * (exit_price - entry_price) * quantity
        turnover = (entry_price + exit_price) * quantity
        costs = (turnover / 2.0) * self.rt_cost
        net_pnl = gross_pnl - costs
        return {
            'symbol': symbol,
            'side': 'LONG' if direction > 0 else 'SHORT',
            'quantity': int(quantity),
            'entry_price': round(entry_price, 2),
            'exit_price': round(exit_price, 2),
            'gross_pnl': round(gross_pnl, 2),
            'transaction_costs': round(costs, 2),
            'net_pnl': round(net_pnl, 2),
            'hypothetical': True,
        }

    def summarize_portfolio(self, trades: list[dict[str, Any]]) -> dict[str, Any]:
        gross = sum(float(t.get('gross_pnl', 0.0)) for t in trades)
        costs = sum(float(t.get('transaction_costs', 0.0)) for t in trades)
        net = sum(float(t.get('net_pnl', 0.0)) for t in trades)
        wins = [t for t in trades if float(t.get('net_pnl', 0.0)) > 0]
        losses = [t for t in trades if float(t.get('net_pnl', 0.0)) < 0]
        gross_win = sum(float(t['net_pnl']) for t in wins)
        gross_loss = abs(sum(float(t['net_pnl']) for t in losses))
        pf = (gross_win / gross_loss) if gross_loss > 0 else 0.0

        equity = self.starting_capital
        peak = equity
        max_dd = 0.0
        for t in trades:
            equity += float(t.get('net_pnl', 0.0))
            peak = max(peak, equity)
            if peak > 0:
                max_dd = max(max_dd, (peak - equity) / peak)

        return {
            'starting_capital': round(self.starting_capital, 2),
            'ending_equity': round(equity, 2),
            'total_trades': len(trades),
            'gross_pnl': round(gross, 2),
            'transaction_costs': round(costs, 2),
            'net_pnl': round(net, 2),
            'win_rate': round(len(wins) / len(trades), 4) if trades else 0.0,
            'profit_factor': round(pf, 3),
            'max_drawdown_pct': round(max_dd * 100.0, 2),
            'hypothetical': True,
        }
