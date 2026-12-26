# Phase 2 Implementation Plan — Data Engineering Foundation

> **Do NOT start Phase 2 until explicitly approved by the user.**

## Objective
Replace ephemeral SQLite + ad-hoc Yahoo fetches with a reliable, validated, persistent **PostgreSQL + Nifty 50 OHLCV Data Pipeline** behind a pluggable provider interface — while keeping the existing Vercel app working undisturbed.

## Exact Implementation Sequence

### Step 1: Database Provisioning & Connection (Day 1)
1. Provision a free **Neon PostgreSQL** database and configure `DATABASE_URL`.
2. Add `psycopg[binary]` (or `psycopg2-binary`) and `alembic` to dependencies.
3. Update `config.py` to support Postgres URLs cleanly (`postgres://` → `postgresql://` normalization) while retaining SQLite fallback for local unit tests.
4. Create initial Alembic migration for Phase 2 core tables only:
   - `stock_master` (seed all 50 Nifty constituents)
   - `sector_master` (seed NSE sectors)
   - `historical_candles`
   - `market_indices`
   - `system_health`
   - Migrate existing `ai_prediction_logs` to persistent Postgres so current learning stops resetting on Vercel.

### Step 2: Pluggable Market Data Provider Interface (Day 2)
1. Create `platform/ingestion/base.py` (`MarketDataProvider` ABC: `fetch_candles()`, `fetch_indices()`, `health_check()`).
2. Implement `YahooFinanceProvider` adapter first (zero cost) reusing `MarketDataService` retry/timeout patterns.
3. Prepare stub interface for `UpstoxProvider` / `KiteProvider` (implemented only after user selects & authorizes a provider).

### Step 3: Data Quality & Validation Layer (Days 3–4)
1. Implement `platform/validation/candle_validator.py`:
   - Enforce UTC storage & `Asia/Kolkata` market-session check (`09:15–15:30 IST`, Mon–Fri, NSE holiday calendar).
   - Reject unfinished candles, negative/zero prices, and broken OHLC invariants.
   - Deduplicate on `(symbol, timeframe, ts_utc)`.
   - Detect missing-bar gaps, stale feeds, and abnormal volume spikes (`> 25×` median).
   - Emit structured validation summaries into `system_health`.
2. Add unit tests covering every validation rule using synthetic bad/good candle fixtures.

### Step 4: Backfill & 5-Minute Ingestion Worker (Days 5–6)
1. Build CLI backfill script to load available historical `1d`, `1h`, `15m`, and `5m` bars for all 50 Nifty stocks + `NIFTY 50` / `BANKNIFTY`.
2. Add Parquet snapshot exporter (`platform/storage/parquet_store.py`) for immutable local/object-storage backups.
3. Build scheduled ingestion worker (`platform/worker/ingest_job.py`) running every 5 minutes during NSE hours (plus post-close final bar reconciliation) with exponential backoff and circuit breaker.

### Step 5: Read-Only Verification & Handoff to Phase 3 (Day 7)
1. Verify all 50 stocks have complete, validated UTC-indexed candles in Postgres.
2. Add a minimal `GET /api/data-health` summary endpoint showing feed freshness, row counts, and gap counts.
3. Confirm existing Terminal (`/`) and Alpha AI (`/bot`) continue working with persistent Postgres prediction logs.

## Phase 2 Exit Criteria
- Zero ephemeral `/tmp/trading.db` loss in production.
- All 50 Nifty stocks ingested & validated on a 5-minute cadence during NSE hours.
- Automated unit tests passing for UTC/IST boundaries and all candle validation rules.
- Parquet historical backup generated and verified.
