"""Date-aware NSE execution cost calculator distinguishing gross vs net P&L (Phase 18)."""
from __future__ import annotations

from typing import Any
from quant.models.config import IntradayCostConfig


def compute_execution_costs(
    *,
    entry_price: float,
    exit_price: float | None,
    qty: int,
    side: str = 'BUY',
    adverse_slippage_inr: float = 0.0,
    effective_date: str = '2026-12-27',
) -> dict[str, Any]:
    cfg = IntradayCostConfig()
    entry_val = abs(entry_price * qty)
    exit_val = abs((exit_price if exit_price is not None else entry_price) * qty)
    turnover = entry_val + exit_val

    brokerage = min(20.0, entry_val * cfg.brokerage_pct_per_leg) + (
        min(20.0, exit_val * cfg.brokerage_pct_per_leg) if exit_price is not None else 0.0
    )
    stt = (exit_val if side.upper() in ('BUY', 'LONG') else entry_val) * cfg.stt_sell_pct
    exch = turnover * cfg.exchange_txn_pct_per_leg
    sebi = turnover * cfg.sebi_pct_per_leg
    stamp = (entry_val if side.upper() in ('BUY', 'LONG') else exit_val) * cfg.stamp_duty_buy_pct
    gst = (brokerage + exch + sebi) * cfg.gst_rate

    total_charges = brokerage + stt + exch + sebi + stamp + gst + max(0.0, adverse_slippage_inr)
    gross_pnl = 0.0
    if exit_price is not None:
        gross_pnl = (exit_price - entry_price) * qty if side.upper() in ('BUY', 'LONG') else (entry_price - exit_price) * qty
    net_pnl = gross_pnl - total_charges

    return {
        'schedule_effective_date': effective_date,
        'turnover_inr': round(turnover, 2),
        'brokerage_inr': round(brokerage, 2),
        'stt_inr': round(stt, 2),
        'exchange_txn_inr': round(exch, 2),
        'sebi_inr': round(sebi, 2),
        'stamp_duty_inr': round(stamp, 2),
        'gst_inr': round(gst, 2),
        'slippage_inr': round(max(0.0, adverse_slippage_inr), 2),
        'total_cost_inr': round(total_charges, 2),
        'gross_pnl_inr': round(gross_pnl, 2),
        'net_pnl_inr': round(net_pnl, 2),
    }
