# Phase 15 Validation Results
- Runtime: **21.84s** on `nifty50_v1` (5 IST days, 50 stocks).
- Current Nifty 50 aggregate regime: **`WEAK_BEARISH`** (`confidence=0.5581`, `trend_strength=30.2%`).
- Stock distribution (50 stocks): `SIDEWAYS: 19`, `STRONG_BEARISH: 17`, `STRONG_BULLISH: 8`, `WEAK_BULLISH: 4`, `WEAK_BEARISH: 2`.
- Volatility distribution: `NORMAL_VOLATILITY: 42`, `LOW_VOLATILITY: 8`.
- Confirmed market transitions (2-bar hysteresis): **15**.
- Production verdict: `production_ready = False` (`5 < 30` trading days).
