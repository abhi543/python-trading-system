# Market Data Provider Architecture (Phase 2 — Day 2)

## Design
All market data access is abstracted behind `MarketDataProvider` in [app/providers/base.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/app/providers/base.py):
- `get_quote(symbol)`
- `get_historical_candles(symbol, timeframe, start, end)`
- `get_latest_candle(symbol, timeframe)`
- `get_market_status()`
- `health_check()`

Downstream code receives normalized immutable dataclasses (`NormalizedCandle`, `NormalizedQuote`) wrapped in `ProviderResponse` with explicit `DataStatus`:
- `VALID` — verified complete real-time data
- `DELAYED` — valid data from delayed/public provider (Yahoo Finance)
- `MISSING` — provider responded, but no usable candles/prices were present
- `UNAVAILABLE` — symbol or timeframe not supported/found
- `FAILED` — network error, timeout, rate limit (HTTP 429), 5xx, or malformed payload

**Rule:** Missing/null OHLC values are **skipped and counted** (`skipped_null`), never fabricated.

## Implementations & Registry
- **Active:** `YahooFinanceProvider` ([app/providers/yahoo_provider.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/app/providers/yahoo_provider.py))
  - Uses `requests` directly (no extra `yfinance` dependency).
  - Bounded retries with exponential backoff on HTTP `429` / `5xx` / timeouts.
  - Configurable request budget (`max_requests_per_minute`) and bounded concurrency (`fetch_batch`).
  - Tracks live stats (`requests_total`, `requests_ok`, `requests_failed`, `rate_limited`, `last_error`, `last_latency_ms`).
- **Reserved for Future Phases:** `zerodha_kite` and `upstox` in [app/providers/config.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/app/providers/config.py) (raises `NotImplementedError` until implemented).
