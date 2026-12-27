# Phase 15 Multi-Timeframe Analysis
Computes backward-looking returns across 5 timeframes from 5m candles:
- `5m` (1 bar), `15m` (3 bars), `30m` (6 bars), `1h` (12 bars), `daily_proxy` (75 bars).
Outputs `alignment` (`ALIGNED_BULLISH`, `ALIGNED_BEARISH`, `CONFLICTED`, `MIXED_SIDEWAYS`, `INSUFFICIENT_DATA`) and a human-readable `interpretation`.
