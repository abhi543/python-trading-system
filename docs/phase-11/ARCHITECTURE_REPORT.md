# Architecture Report — Phase 11

Extends Phases 1–10 cleanly inside `quant/execution/`:
- `entry_timing.py` — 5 entry decisions (`ENTER_NOW`, `WAIT_FOR_BETTER_ENTRY`, `WAIT_FOR_CONFIRMATION`, `ENTRY_MISSED`, `CANCEL_TRADE`) with expiry.
- `liquidity_slippage.py` — 4 liquidity classes + explicitly labeled `SIMULATED` slippage model (never fabricates bid/ask depth).
- `strategies.py` — Market, Limit (`touch != fill`), Passive, and Staggered slice simulator (`sum(slices) == approved_qty`).
- `execution_score.py` — 0–100 Execution Quality Score (separate from profit probability).
- `execution_plan.py` — Unified buy/sell/round-trip Indian cost breakdown.
- `/execution` (`execution.html`) + `POST /api/platform/execution-plan`.
- Zero live broker orders.
