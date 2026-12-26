# Market Data Specification — NSE Nifty 50 Platform

> **Target Market:** National Stock Exchange of India (NSE)  
> **Initial Universe:** All 50 Nifty 50 constituents (+ index benchmarks)  
> **Current Integration:** Unofficial Yahoo Finance v8 Chart JSON endpoint only (no broker API connected).

## 1. Data Category Matrix

| Category | Required Fields | Available Now? | Permissions / API | Historical Depth (Provider Dependent) | Update Freq | Est. Storage (50 Stocks / Year)* | Limitations & Alternatives |
|---|---|---|---|---|---|---|---|
| **A. Price Data (OHLCV)** | `1m`, `5m`, `15m`, `1h`, `1d` OHLCV | **Partial** (`5m`, `15m`, `1d` via Yahoo) | None for Yahoo; paid API key for broker feeds | Yahoo: ~7d (`1m`), ~60d (`5m/15m`), years (`1d`). Zerodha Kite Connect / Upstox historical APIs vary by interval and plan | 1–5 min | `1m`: ~1.4 GB raw CSV / ~180 MB Parquet; `5m`: ~280 MB raw / ~35 MB Parquet | Yahoo is unofficial, delayed, and lacks guaranteed SLAs. Alternatives: **Zerodha Kite Connect**, **Upstox API**, **TrueData**, **Global Datafeeds** |
| **B. Market & Index Data** | Nifty 50, Bank Nifty, NSE sector indices, Adv/Dec breadth, relative strength | **No** (not ingested) | Standard index feed subscription (check provider terms) | Years of `1d`; months of intraday on paid feeds | 1–5 min | ~20–50 MB/year | Must verify whether broker API includes all NSE sectoral indices (`NIFTY IT`, `NIFTY BANK`, `NIFTY AUTO`, etc.) |
| **C. Volume Data** | Traded qty, traded value, RVOL, VWAP inputs, Volume Profile bins | **Partial** (qty & rolling VWAP approx from Yahoo bars) | Same as OHLCV | Same as OHLCV | 1–5 min | Included in OHLCV + ~60 MB/yr derived features | True Volume Profile needs tick/1m granularity; Yahoo volume can occasionally have zero/stale bars |
| **D. Market Microstructure** | Bid/ask prices & qty, order-book depth (L2/5-depth/20-depth), spread | **No** | Broker WebSocket API (e.g., Kite Connect `full` mode = 5-depth; check current docs for higher depth limits) | **Not available historically** via standard retail APIs; must be captured live | Real-time tick / 1–5s snapshots | **High:** 5-depth @ 1s × 50 stocks × 375m ≈ 1.1M rows/day (~50–100 GB/yr uncompressed, much less in Parquet) | Do **not** assume unlimited depth or historical L2 from Zerodha/Upstox. Postpone live L2 storage until Phase 4+ unless needed |
| **E. Contextual Data** | Corporate announcements, earnings dates, dividends/splits, news | **No** | NSE official feeds / corporate-action providers / news APIs | Years for splits/dividends/earnings | Hourly / daily | ~5–20 MB/year | Required mainly for corporate-action price adjustment and event-volatility filters |

*\*Estimates assume ~250 NSE trading days/year × 375 trading minutes/day (09:15–15:30 IST). Actual sizes depend on compression and schema.*

## 2. Data Quality & Validation Architecture (Design Only — Do Not Implement in Phase 1)

All timestamps **must be stored internally in UTC** (`TIMESTAMPTZ`), with **`Asia/Kolkata` (IST)** used exclusively for NSE trading-session logic (`09:15:00`–`15:30:00 IST`) and UI display.

### Validation Rules

| Check | Rule | Failure Handling |
|---|---|---|
| **Missing candles** | Expected bar count per session (`75` × `5m` bars, `25` × `15m` bars) | Flag gap in `system_health`; do **not** forward-fill across session boundaries; mark bar invalid for labeling |
| **Duplicate candles** | Unique constraint on `(symbol, timeframe, ts_utc)` | Upsert latest complete bar; log duplicate warning |
| **Stale prices** | `now_utc - last_bar_ts_utc > 2 × timeframe` during market hours | Mark feed `STALE` in `system_health`; **halt** new forecast signals for affected stock |
| **Invalid timestamps** | Outside `09:15–15:30 IST` or on weekend / NSE holiday | Quarantine row; reject from `historical_candles` |
| **OHLC invariants** | `high >= max(open, close, low)`, `low <= min(open, close, high)`, all prices `> 0` | Reject row; alert data health monitor |
| **Abnormal volume** | `volume < 0` or `volume > 25×` 20-bar median (unverified spike) | Flag `ANOMALY`; clip/winsorize before feature engineering |
| **Unfinished candles** | Current in-progress bar (`bar_end_utc > now_utc`) | Never feed into finalized training labels or completed feature history |
| **Corporate actions** | Unadjusted overnight jump `> 15%` matching ex-date split/bonus | Flag for adjustment factor verification; pause ML training on unadjusted series |
| **Source interruption** | Provider HTTP `429` / `5xx` / WebSocket disconnect `> 30s` | Exponential backoff, circuit breaker, degrade UI banner to `DEGRADED` |

## 3. Recommended Provider Strategy

- **Development / Prototyping (Phase 2 initial pipeline):** Keep Yahoo Finance adapter strictly behind a **pluggable `MarketDataProvider` interface** for low-cost schema and validation testing.
- **Production Nifty 50 Forecasting:** Evaluate **Zerodha Kite Connect** or **Upstox API** (verify current historical intraday limits, rate limits, WebSocket symbol limits, and subscription fees directly in official provider documentation before subscribing). Never purchase subscriptions during Phase 1.
