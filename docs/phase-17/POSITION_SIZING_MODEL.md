# Position Sizing Model (Phase 17)
- Validates stop-loss direction (`LONG`: SL < entry < target; `SHORT`: target < entry < SL) and NSE tick size (`₹0.05`).
- Floors approved quantity by both risk budget (`min(max_risk_per_trade * mult, daily_loss_headroom) / |entry - SL|`) and margin cap (`available_capital * max_leverage / entry`).
- Computes estimated round-trip NSE costs and net R:R (`>= 1.5`).
