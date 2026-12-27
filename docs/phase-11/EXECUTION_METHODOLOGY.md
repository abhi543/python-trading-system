# Execution Methodology — Phase 11

Every trade plan produced by `build_execution_plan()` runs **after** Phase 10 risk approval, never exceeds approved quantity, marks simulated values explicitly (`simulated = True`), and separates buy-side, sell-side, GST, and simulated slippage costs.
