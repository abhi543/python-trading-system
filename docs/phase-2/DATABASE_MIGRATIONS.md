# Phase 2 Database Migrations & Rollback Guide

## Alembic Configuration
- `alembic.ini` points to `migrations/`.
- `migrations/env.py` reads `DATABASE_URL` via `config.get_database_uri()` (overrideable with `-x db_url=...`), imports both `app.models.trading` and `app.models.data_engineering`, and uses `render_as_batch=True` for SQLite compatibility.
- **Safety guard (`PROTECTED_LEGACY_TABLES`):** Existing legacy tables in local `trading.db` (`after_hours_*`, `swing_*`, `crypto_*`) are excluded from autogenerate so Alembic never proposes dropping them.

## Migration Commands

```bash
# Check current revision
alembic current

# Upgrade to latest revision (Neon PostgreSQL via DATABASE_URL)
alembic upgrade head

# Upgrade a specific test database copy
alembic -x db_url=sqlite:///path/to/copy.db upgrade head

# Roll back Day 1 migration cleanly
alembic downgrade -1
# (or back to empty migration state)
alembic downgrade base
```

## Rollback Verification (`0001_phase2_day1`)
- `downgrade()` drops the `model_identifier` index & column from `ai_prediction_logs` (preserving all existing prediction rows) and drops `system_health`, `market_indices`, `historical_candles`, `stock_master`, and `sector_master`.
- Verified via `pytest tests/test_day1_database.py` on an isolated temporary copy of `trading.db`.
