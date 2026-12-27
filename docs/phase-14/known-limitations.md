# Phase 14 Known Limitations

1. **Short historical depth:** `nifty50_v1` contains **5 IST trading days** (`2026-12-18` → `2026-12-24`). Until **30–90+ trading days** accumulate, all models remain `PRACTICE_ONLY`.
2. **Delayed market data:** Yahoo Finance 5m bars are delayed and not exchange-grade tick/order-book data.
3. **No live broker orders:** Zerodha Kite Connect is not connected; `live_trading_enabled = False`.
4. **No live retraining inside Flask:** Heavy training runs offline (`python -m quant.forecasting.engine`) and Vercel serves the saved read-only snapshot (`app/data/phase14_snapshot.json`).
5. **High-null long MAs excluded:** Features with >20% nulls (e.g., `sma_200`, `ema_200`) are automatically skipped on the 5-day dataset.
