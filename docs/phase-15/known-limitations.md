# Phase 15 Known Limitations
1. Only **5 IST trading days** exist in `nifty50_v1` — regime stats are observational only (`PRACTICE_ONLY`).
2. `daily_proxy` uses 75 trailing 5m bars (~1 trading day) rather than multi-month daily bars.
3. No HMM/GMM/ML regime classifier promoted yet; deferred until `>= 30` trading days allow rigorous chronological validation against the rule-based baseline.
4. Regime compatibility never modifies live risk limits or places broker orders.
