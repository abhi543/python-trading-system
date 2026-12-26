# Yahoo Finance Provider Limitations

The Phase 2 `YahooFinanceProvider` uses Yahoo Finance's public v8 Chart JSON endpoint. Known limitations:

| Area | Limitation |
|---|---|
| **Intraday Retention** | `1m`: ~7 days max; `5m` / `15m`: ~60 days max; `1h`: ~730 days max; `1d`: multi-year. `YahooFinanceProvider` clamps older `start` timestamps to these caps automatically. |
| **SLA / Official Support** | Unofficial public endpoint — no SLA, subject to HTTP `429` throttling or schema changes. |
| **Latency** | Quotes and bars may be delayed; explicitly tagged `DataStatus.DELAYED`. |
| **Null / Missing Bars** | Occasional null OHLC entries during low-liquidity or session boundary minutes; skipped without fabrication and counted in `metadata['skipped_null']`. |
| **Order-Book Depth / Microstructure** | Not available (no bid/ask ladders or L2 depth). |
| **Corporate Actions / Breadth** | No advance/decline breadth or NSE announcement feed. |
| **Production Path** | Replace with a licensed broker/data feed (`ZerodhaKiteProvider` or `UpstoxProvider`) behind `MarketDataProvider` before any live real-money execution. |
