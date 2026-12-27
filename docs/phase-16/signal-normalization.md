# Phase 16 Signal Normalization
Every adapter returns: `source`, `symbol`, `timestamp`, `direction` (`BULLISH` / `BEARISH` / `NEUTRAL` / `UNAVAILABLE`), `strength` (0–1), `reliability` (0–1), `confidence` (0–1), `data_quality` (0–1), `freshness`, `evidence`, `warnings`, `source_version`.
`UNAVAILABLE` is **never** silently treated as `NEUTRAL`.
