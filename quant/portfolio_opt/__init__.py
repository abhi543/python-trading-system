"""
Phase 19 — Advanced Portfolio Optimization & Intelligent Capital Allocation Engine.

Runs strictly in SHADOW mode (`allocation_mode='SHADOW'`, `auto_allocate=False`).
Comfortable leaving capital unused; never exceeds Phase 13/17 hard limits.
"""
from quant.portfolio_opt.ranking import rank_consensus_opportunities
from quant.portfolio_opt.allocator import allocate_portfolio_capital
from quant.portfolio_opt.reservations import CapitalReservationLedger, reservation_ledger

__all__ = [
    'rank_consensus_opportunities',
    'allocate_portfolio_capital',
    'CapitalReservationLedger',
    'reservation_ledger',
]
