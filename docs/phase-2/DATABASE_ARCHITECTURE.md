# Phase 2 Database Architecture (Day 1)

## Shared ORM Design
- Flask, FastAPI, and the background ingestion worker share **one** SQLAlchemy metadata (`app.db.Model`) — **no duplicate models**.
- Environment-aware configuration in [config.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/config.py):
  - Normalizes `postgres://` and `postgresql://` URLs to `postgresql+psycopg://`.
  - **Vercel serverless + PostgreSQL:** uses `NullPool` + `pool_pre_ping=True`.
  - **Railway / persistent host + PostgreSQL:** uses `QueuePool` (`pool_size=5`, `max_overflow=5`, `pool_timeout=15`, `pool_recycle=1800`, `pool_pre_ping=True`).
  - **Local development (default):** uses SQLite `trading.db`.
- Shared engine, transactional session manager, health check, and idempotent upsert helper (`ON CONFLICT DO UPDATE` for both PostgreSQL and SQLite) live in [app/database.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/app/database.py).

## Day 1 Tables ([app/models/data_engineering.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/app/models/data_engineering.py))

| Table | Key Constraints & Precision |
|---|---|
| `sector_master` | `sector_name` UNIQUE & indexed; UTC `created_at` |
| `stock_master` | `symbol` UNIQUE & indexed; FK `sector_id -> sector_master.id`; `is_active` indexed |
| `historical_candles` | UNIQUE `(symbol, timeframe, timestamp_utc)`; composite index `(symbol, timeframe, timestamp_utc)`; `Numeric(14, 4)` OHLC; `BigInteger` volume |
| `market_indices` | UNIQUE `(symbol, timeframe, timestamp_utc)`; composite index `(symbol, timeframe, timestamp_utc)`; `Numeric(14, 4)` OHLC |
| `system_health` | `component` UNIQUE; DB column `metadata` mapped to Python attr `metadata_json` (avoids SQLAlchemy reserved `.metadata`) |
| `ai_prediction_logs` *(extended)* | Preserves existing table & data; adds indexed `model_identifier` (`VARCHAR(64)`) |

## Neon PostgreSQL Setup Instructions
1. Create a **Neon PostgreSQL** database (or add Neon via Vercel Storage).
2. Set `DATABASE_URL` in:
   - Local `.env` (never commit `.env`!)
   - Vercel Project Settings → Environment Variables (use Neon's `-pooler` connection string for serverless).
   - Railway Service A (FastAPI) & Service B (Worker) environment variables.
3. Run Alembic migration and seed Nifty 50:
   ```bash
   alembic upgrade head
   python -m scripts.seed_nifty50
   ```
