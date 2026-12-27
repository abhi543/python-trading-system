# Phase 10 Architecture & Implementation Report

Extends Phases 1–9 cleanly inside `quant/risk/` without rebuilding or duplicating existing code:
- `profile.py` — Configurable INR `RiskProfile` (capital, max risk/trade, max daily loss, max positions, max trades/day, stock/sector/portfolio exposure caps, min R:R, consecutive loss cap).
- `position_sizing.py` — Whole-share floor rounding respecting risk %, capital, exposure caps, and NSE intraday costs.
- `portfolio_guard.py` — Stock/sector/long/short concentration + daily loss & consecutive-loss circuit breaker.
- `approval_engine.py` — 10-check final Trade Approval Engine (`APPROVED`, `APPROVED_WITH_CAUTION`, `REJECTED`, `WAIT_FOR_BETTER_ENTRY`).
- `/risk` (`risk.html`) upgraded with **Phase 10 Intelligent Position Sizer & 10-Check Trade Approval** alongside the existing Position-Risk Calculator.
- Zero live broker orders; decision-support only.
