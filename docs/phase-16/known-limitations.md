# Phase 16 Known Limitations
1. Only **5 IST trading days** exist (`production_ready = False`).
2. `MARKET_REGIME` and `TECHNICAL` are highly correlated (`r = 0.844` on 1H); mitigated via group caps, not eliminated.
3. Trade Quality Score is **experimental** until validated against `>= 30` days of live outcomes.
4. Consensus generates proposals only — never executes orders or overrides the Risk Engine.
