# Phase 4 Readiness Report

## Ready Now
- Modular, leakage-free `quant/features/` pipeline producing **296 columns** + separated **1h/2h/3h** intraday labels (`12/24/36` completed `5m` bars).
- Atomic reproducible Parquet snapshot exporter (`features.parquet`, `labels.parquet`, `manifest.json`).
- Wide Postgres ORM models + Alembic migration `0002_phase3_features`.
- 9 auth-protected `/api/features/*` research endpoints.
- **36/36** automated tests passing; **50-stock** benchmark `47.49s` / `181.3 MB`.

## Prerequisites Before Phase 4 Model Training
1. Run full **50-stock historical backfill** (`5m`, `15m`, `1h`, `1d`) + sector indices into **Neon PostgreSQL** (currently only 3 stocks + `^NSEI` from smoke test).
2. Apply Alembic `0002_phase3_features` on Neon (`venv\Scripts\python.exe -m alembic upgrade head`).
3. Generate the first production Parquet research snapshot (`features.parquet` + `labels.parquet` + `manifest.json`) before training LightGBM / XGBoost / Logistic baselines.

> **Phase 4 (Model Training) has NOT been started.**
