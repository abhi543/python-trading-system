# Phase 16 Cost Analysis
Reuses `quant/models/config.py::IntradayCostConfig().round_trip_cost_pct()` (~`0.11%` incl. brokerage, STT, exchange fees, SEBI, stamp duty, GST, and conservative slippage).
Expected net move = `|expected_gross_move_pct| - round_trip_cost_pct`.
Proposals are blocked (`NO_TRADE`) unless `expected_net_move_pct > 0.05%`.
