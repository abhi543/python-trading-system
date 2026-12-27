# Execution Strategies (Phase 18)
- `DIRECT_EXECUTION` (`MARKET`) only when spread `<= 0.05%`, `rvol >= 1.2x`, and urgency is `HIGH`.
- `LIMIT_EXECUTION` (`LIMIT`) when spread is wide, volatility is high, or spread is unavailable.
- `CONTROLLED_SLICING` (`LIMIT`) when order qty > 5% of average bar volume.
- Never silently increases approved quantity.
