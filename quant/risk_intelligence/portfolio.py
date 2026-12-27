"""Portfolio-level exposure, concentration, drawdown & risk budget (Phase 17)."""
from __future__ import annotations

from collections import defaultdict
from typing import Any

from app.services.platform_config import platform_config


def compute_portfolio_risk_snapshot(
    positions: list[dict[str, Any]] | None = None,
    pending_orders: list[dict[str, Any]] | None = None,
    *,
    realized_pnl_today: float = 0.0,
    peak_equity: float | None = None,
    account_mode: str = 'PAPER',
) -> dict[str, Any]:
    """Compute portfolio exposure strictly against Phase 13 single-source config."""
    cfg = platform_config.get()
    positions = positions or []
    pending_orders = pending_orders or []

    capital = float(cfg.starting_capital_inr)
    long_exp = 0.0
    short_exp = 0.0
    unrealized_pnl = 0.0
    total_stop_risk = 0.0
    by_stock: dict[str, float] = defaultdict(float)
    by_sector: dict[str, float] = defaultdict(float)
    by_strategy: dict[str, float] = defaultdict(float)
    by_horizon: dict[str, float] = defaultdict(float)

    for p in positions:
        sym = str(p.get('symbol', 'UNKNOWN'))
        side = str(p.get('side', 'LONG')).upper()
        qty = float(p.get('qty', 0) or 0)
        entry = float(p.get('entry_price', 0) or 0)
        ltp = float(p.get('current_price', entry) or entry)
        sl = float(p.get('stop_loss', 0) or 0)
        notional = abs(qty * ltp)
        if side in ('SHORT', 'SELL'):
            short_exp += notional
            unrealized_pnl += (entry - ltp) * qty
        else:
            long_exp += notional
            unrealized_pnl += (ltp - entry) * qty
        if sl > 0:
            total_stop_risk += abs(ltp - sl) * qty
        by_stock[sym] += notional
        by_sector[str(p.get('sector', 'UNCLASSIFIED'))] += notional
        by_strategy[str(p.get('strategy', 'MANUAL'))] += notional
        by_horizon[str(p.get('horizon', 'UNSPECIFIED'))] += notional

    pending_exp = sum(
        abs(float(o.get('qty', 0) or 0) * float(o.get('price', 0) or 0))
        for o in pending_orders
    )
    gross_exp = long_exp + short_exp
    net_exp = long_exp - short_exp
    margin_used = gross_exp / max(cfg.max_leverage, 1.0)
    margin_util_pct = (margin_used / capital * 100.0) if capital > 0 else 0.0
    available_capital = max(0.0, capital - margin_used)

    equity = capital + realized_pnl_today + unrealized_pnl
    peak = max(equity, float(peak_equity)) if peak_equity is not None else max(capital, equity)
    drawdown_inr = max(0.0, peak - equity)
    drawdown_pct = (drawdown_inr / peak * 100.0) if peak > 0 else 0.0

    daily_loss_limit_inr = capital * (cfg.max_daily_loss_pct / 100.0)
    daily_loss_used_inr = max(0.0, -(realized_pnl_today + min(0.0, unrealized_pnl)))
    daily_loss_headroom_inr = max(0.0, daily_loss_limit_inr - daily_loss_used_inr)

    max_port_exp_inr = capital * cfg.max_leverage * (cfg.max_portfolio_exposure_pct / 100.0)
    max_trade_risk_inr = capital * (cfg.max_risk_per_trade_pct / 100.0)

    alerts: list[str] = []
    if daily_loss_headroom_inr <= 0:
        alerts.append('DAILY_LOSS_LIMIT_REACHED')
    elif daily_loss_used_inr >= capital * (cfg.soft_daily_loss_alert_pct / 100.0):
        alerts.append('SOFT_DAILY_LOSS_ALERT')
    if margin_util_pct >= cfg.max_margin_utilization_pct:
        alerts.append('MARGIN_UTILIZATION_HIGH')
    for sym, exp in by_stock.items():
        if exp > capital * cfg.max_leverage * (cfg.max_stock_exposure_pct / 100.0):
            alerts.append(f'STOCK_CONCENTRATION:{sym}')
    for sec, exp in by_sector.items():
        if exp > capital * cfg.max_leverage * (cfg.max_sector_exposure_pct / 100.0):
            alerts.append(f'SECTOR_CONCENTRATION:{sec}')

    return {
        'account_mode': account_mode.upper(),
        'config_version': cfg.config_version,
        'starting_capital_inr': round(capital, 2),
        'current_equity_inr': round(equity, 2),
        'available_capital_inr': round(available_capital, 2),
        'margin_used_inr': round(margin_used, 2),
        'margin_utilization_pct': round(margin_util_pct, 2),
        'long_exposure_inr': round(long_exp, 2),
        'short_exposure_inr': round(short_exp, 2),
        'gross_exposure_inr': round(gross_exp, 2),
        'net_exposure_inr': round(net_exp, 2),
        'pending_order_exposure_inr': round(pending_exp, 2),
        'max_portfolio_exposure_inr': round(max_port_exp_inr, 2),
        'total_stop_risk_inr': round(total_stop_risk, 2),
        'realized_pnl_today_inr': round(realized_pnl_today, 2),
        'unrealized_pnl_inr': round(unrealized_pnl, 2),
        'drawdown_inr': round(drawdown_inr, 2),
        'drawdown_pct': round(drawdown_pct, 3),
        'daily_loss_limit_inr': round(daily_loss_limit_inr, 2),
        'daily_loss_headroom_inr': round(daily_loss_headroom_inr, 2),
        'max_risk_per_trade_inr': round(max_trade_risk_inr, 2),
        'open_positions_count': len(positions),
        'max_simultaneous_positions': cfg.max_simultaneous_positions,
        'exposure_by_stock': {k: round(v, 2) for k, v in by_stock.items()},
        'exposure_by_sector': {k: round(v, 2) for k, v in by_sector.items()},
        'exposure_by_strategy': {k: round(v, 2) for k, v in by_strategy.items()},
        'exposure_by_horizon': {k: round(v, 2) for k, v in by_horizon.items()},
        'alerts': alerts,
    }
