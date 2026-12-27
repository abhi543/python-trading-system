# Execution Cost Model (Phase 18)
Date-aware NSE charge schedule (`effective_date = '2026-12-27'`) in `quant/oms/cost_model.py`:
Calculates brokerage (capped `₹20`/order), STT, exchange transaction fee, SEBI fee, stamp duty, GST, adverse slippage, **Gross P&L**, and **Net P&L**.
