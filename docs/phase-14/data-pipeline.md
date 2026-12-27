# Phase 14 Data Pipeline

- **Universe:** 50 NSE Nifty 50 stocks (`nifty50_v1` dataset).
- **Primary timeframe:** 5-minute OHLCV candles from Yahoo Finance (delayed; NOT exchange-grade tick data).
- **Normalization:** All timestamps stored in UTC internally, converted to `Asia/Kolkata` for session-date grouping and overnight boundary enforcement.
- **Deduplication:** Deterministic `(symbol, timestamp_utc)` deduplication (`keep='last'`).
- **Missing data handling:** Missing future bars or overnight gaps are explicitly marked `INCOMPLETE_OR_OVERNIGHT` and excluded from labels. No synthetic candles are fabricated.
