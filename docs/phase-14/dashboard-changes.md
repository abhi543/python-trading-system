# Phase 14 Dashboard Changes

- Added **Forecasts** link under **BOTS** in `app/templates/base.html` pointing to `/forecasts`.
- Created `app/templates/forecasts.html`:
  - Honest `PRACTICE ONLY · NO LIVE ORDERS` badge.
  - 4 horizon benchmark cards (`30M`, `1H`, `2H`, `3H`) showing selected model, baseline verdict, log-loss, and 80% PI coverage.
  - Filters for symbol, horizon, and direction (`BULLISH`, `BEARISH`, `NEUTRAL`).
  - 50-stock multi-horizon table (`Symbol | Current Price | 30M | 1H | 2H | 3H | Reliability`).
  - Explicit note that confidence is not a guaranteed probability of profit.
