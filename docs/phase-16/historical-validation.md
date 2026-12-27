# Phase 16 Historical Validation
Snapshot run on `nifty50_v1` (5 IST days, 50 stocks, **2.44s**):
- **Breadth advancing:** `64.0%`
- **`30M`:** `NO_TRADE: 50/50` (baseline prior expected moves do not clear cost)
- **`1H`:** `NO_TRADE: 50/50` (same — refuses to trade noise)
- **`2H`:** `BUY_CANDIDATE: 6`, `SELL_CANDIDATE: 8`, `HOLD: 10`, `NO_TRADE: 26`
- **`3H`:** `BUY_CANDIDATE: 6`, `SELL_CANDIDATE: 1`, `HOLD: 3`, `NO_TRADE: 40`

Because only 5 trading days exist, we do **NOT** claim consensus outperforms individual models out-of-sample yet (`production_ready = False`).
