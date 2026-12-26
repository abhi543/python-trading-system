# Historical Backfill & Parquet Archive Report (Phase 2 — Days 5–6)

## Backfill Design (`app/ingestion/service.py`)
- **Universe:** All 50 Nifty constituents (`NIFTY_50_DEFAULT[:50]`) + key NSE indices (`^NSEI`, `^NSEBANK`, `^CNXIT`, `^CNXAUTO`, `^CNXPHARMA`, `^CNXFMCG`, `^CNXMETAL`).
- **Timeframes:** `1m` (≤7d), `5m` (≤60d), `15m` (≤60d), `1h` (≤730d), `1d` (multi-year) — automatically clamped to Yahoo Finance retention limits inside `YahooFinanceProvider`.
- **Pipeline:** `MarketDataProvider` → `CandleValidator` → idempotent `ON CONFLICT DO UPDATE` upsert (`historical_candles` / `market_indices`) → `system_health`.
- **Resumable Progress:** Saves completed `{symbol}:{timeframe}` keys to a JSON checkpoint file (`resume_file`) so interrupted backfills resume safely without duplicating work.
- **Explicit Failure Reporting:** Unavailable/failed symbols are recorded explicitly in `summary['unavailable']` (never silently marked successful).

## Parquet Archives (`app/storage/parquet_store.py`)
- **Layout:** `{ARCHIVE_DIR}/{symbol}/{timeframe}/{year}/{month:02d}/candles.parquet` (Zstd-compressed).
- **Atomic Writes:** Writes to a temporary file in the target directory, reads back to verify row count, then replaces atomically via `os.replace()`.
- **Deduplication:** Merges with existing partition data and deduplicates on `(symbol, timeframe, timestamp_utc)`.
- **Production Storage:** Set `ARCHIVE_DIR` to a mounted persistent volume or sync to S3/Cloudflare R2 — do **not** rely on ephemeral container temp storage.
