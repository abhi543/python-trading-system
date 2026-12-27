# Paper-Execution Assumptions — Phase 11

1. Limit orders require explicit penetration past the limit price (`0.05%` default) — **touching does not fill**.
2. Missing bid/ask depth is labeled `UNAVAILABLE` / `SIMULATED` — never fabricated.
3. Staggered entries never exceed the Phase 10 approved quantity.
4. Simulated fills are strictly separate from live broker executions (disabled).
