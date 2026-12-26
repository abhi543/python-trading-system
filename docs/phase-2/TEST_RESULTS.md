# Phase 2 Test Results

All automated tests run via `venv\Scripts\python.exe -m pytest tests/ -v`:

- **Day 1 (`tests/test_day1_database.py`) — 7 tests:** DB URL normalization, pooling options, Alembic upgrade/downgrade preserving existing rows & legacy tables (on temporary SQLite copy), unique constraint & idempotent upsert, idempotent Nifty 50 seed, `system_health`/`market_indices` models, Flask route regression.
- **Day 2 (`tests/test_day2_providers.py`) — 8 tests:** Valid quote/candle normalization, null skipping without fabrication, empty/malformed responses, `429` retry backoff, timeout error recording, `MarketDataProvider` substitutability & registry, unsupported timeframe & health check, Flask route regression.
- **Days 3–4 (`tests/test_day3_validator.py`) — 6 tests:** UTC/IST boundaries & holidays/special sessions, OHLC invariants & future timestamps, exact & conflicting duplicates, unfinished candle exclusion, `>25×` volume spike & `>=15%` corporate-action gap flagging (retained), missing intervals & stale feeds.
- **Days 5–6 (`tests/test_day5_ingestion.py`) — 4 tests:** Market-closed skip & idempotent ingestion cycle, backfill unavailable-symbol reporting & resume checkpoint, atomic Zstd Parquet export & read-back deduplication, APScheduler controlled job registration (`max_instances=1`, `coalesce=True`).
- **Day 7 (`tests/test_day7_fastapi_security.py`) — 4 tests:** PBKDF2 hashing/verification, `/health` & `/api/data-health` JSON checks, `401` rejection for missing/invalid auth & `200` for valid worker/admin credentials with zero secret leakage, Flask route regression.
