"""
Phase 18 — Intelligent Trade Execution Engine & Centralized OMS.

Runs strictly in PAPER_SHADOW mode (`live_execution_enabled=False`).
Every order requires a valid risk authorization token from the Risk Engine.
Zero blind retries on uncertain broker submissions.
"""
from quant.oms.order_types import select_order_type, compute_slippage
from quant.oms.cost_model import compute_execution_costs
from quant.oms.oms import ORDER_STATES, CentralizedOMS, oms_engine
from quant.oms.reconciliation import reconcile_internal_vs_broker

__all__ = [
    'ORDER_STATES',
    'CentralizedOMS',
    'oms_engine',
    'select_order_type',
    'compute_slippage',
    'compute_execution_costs',
    'reconcile_internal_vs_broker',
]
