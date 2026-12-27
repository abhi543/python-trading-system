"""
Portfolio Exposure & Daily Risk Protection Guard (Phase 10).
Monitors stock, sector, total exposure, daily net P&L, trades count, and consecutive losses.
Never closes live positions or places broker orders.
"""
from typing import Any
from quant.risk.profile import RiskProfile


def evaluate_portfolio_and_daily_guard(
    open_positions: list[dict[str, Any]],
    profile: RiskProfile,
    daily_realized_pnl: float = 0.0,
    daily_unrealized_pnl: float = 0.0,
    daily_costs: float = 0.0,
    trades_today: int = 0,
    consecutive_losses: int = 0,
) -> dict[str, Any]:
    total_exposure = 0.0
    long_exp = 0.0
    short_exp = 0.0
    total_risk_at_stop = 0.0
    stock_exp: dict[str, float] = {}
    sector_exp: dict[str, float] = {}

    for pos in open_positions:
        val = abs(float(pos.get('value', float(pos.get('price', 0)) * int(pos.get('quantity', 0)))))
        sym = str(pos.get('symbol', 'UNKNOWN'))
        sec = str(pos.get('sector', 'Other'))
        side = str(pos.get('side', 'LONG')).upper()
        total_exposure += val
        if side == 'SHORT':
            short_exp += val
        else:
            long_exp += val
        stock_exp[sym] = stock_exp.get(sym, 0.0) + val
        sector_exp[sec] = sector_exp.get(sec, 0.0) + val
        total_risk_at_stop += max(0.0, float(pos.get('risk_at_stop', 0.0)))

    daily_net_pnl = daily_realized_pnl + daily_unrealized_pnl - daily_costs
    max_daily_loss_rs = profile.total_capital * (profile.max_daily_loss_pct / 100.0)
    remaining_daily_risk = max(0.0, max_daily_loss_rs + daily_net_pnl)

    restrictions: list[str] = []
    if daily_net_pnl <= -max_daily_loss_rs:
        restrictions.append(f'DAILY_LOSS_LIMIT_HIT (net ₹{daily_net_pnl:,.2f} <= -₹{max_daily_loss_rs:,.2f})')
    if consecutive_losses >= profile.max_consecutive_losses:
        restrictions.append(f'MAX_CONSECUTIVE_LOSSES ({consecutive_losses}/{profile.max_consecutive_losses})')
    if trades_today >= profile.max_trades_per_day:
        restrictions.append(f'MAX_TRADES_PER_DAY ({trades_today}/{profile.max_trades_per_day})')
    if len(open_positions) >= profile.max_open_positions:
        restrictions.append(f'MAX_OPEN_POSITIONS ({len(open_positions)}/{profile.max_open_positions})')

    return {
        'risk_restricted': len(restrictions) > 0,
        'restrictions': restrictions,
        'open_positions_count': len(open_positions),
        'total_exposure_rs': round(total_exposure, 2),
        'total_exposure_pct': round((total_exposure / profile.total_capital) * 100.0, 2) if profile.total_capital > 0 else 0.0,
        'long_exposure_rs': round(long_exp, 2),
        'short_exposure_rs': round(short_exp, 2),
        'total_risk_at_stop_rs': round(total_risk_at_stop, 2),
        'daily_net_pnl_rs': round(daily_net_pnl, 2),
        'max_daily_loss_rs': round(max_daily_loss_rs, 2),
        'remaining_daily_risk_rs': round(remaining_daily_risk, 2),
        'stock_exposure_rs': {k: round(v, 2) for k, v in stock_exp.items()},
        'sector_exposure_rs': {k: round(v, 2) for k, v in sector_exp.items()},
    }
