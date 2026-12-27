# Position-Sizing Methodology — Phase 10

`qty_by_risk = floor((capital × risk_pct) / (|entry - stop| + entry × round_trip_cost_pct))`  
`qty_by_cap = floor(min(available_capital, remaining_stock_cap, remaining_portfolio_cap) / entry)`  
`final_qty = max(0, min(qty_by_risk, qty_by_cap))`. If `final_qty < 1`, the trade is **rejected**.
