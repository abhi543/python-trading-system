# ALGO-TRADE Pro — NSE Algorithmic & Quantitative Trading Platform

Incremental institutional quant platform built on **Flask + Vercel** (UI), **FastAPI + APScheduler Worker + Railway** (data & health services), and **Neon PostgreSQL + Alembic + Parquet** (persistent storage).

## Active Pages (Vercel Flask App)
- **Terminal (`/`)**: Manual NSE paper trading (`₹50,000` isolated wallet), TradingView Lightweight Charts, and live **AI Future Forecast (30m/60m)** card.
- **Alpha AI (`/bot`)**: Autonomous 5x MIS intraday desk (`09:15–15:00 IST`), off-hours **Run AI Scan (Dry-Run)**, prediction self-learning loop, 5-day profit streak tracker, and Daily Excel Report export.
- **Health (`/health`)**: Service liveness check.

## Phase 2 Data Engineering Architecture
- **Shared DB & Migrations:** `config.py`, `app/database.py`, `app/models/data_engineering.py`, `migrations/` (`alembic upgrade head`).
- **Market Data Providers:** `app/providers/` (`MarketDataProvider` ABC + `YahooFinanceProvider`; future `zerodha_kite` / `upstox` stubs).
- **Validation Engine:** `app/validation/` (`NSECalendar` + `CandleValidator`).
- **Ingestion & Archives:** `app/ingestion/service.py`, `app/storage/parquet_store.py`, `app/worker/scheduler.py` (`python -m app.worker.scheduler`).
- **FastAPI Data-Health Service:** `app/fastapi_app.py` (`uvicorn app.fastapi_app:app --host 0.0.0.0 --port 8000`).
- **Security:** `app/security.py` (PBKDF2 hashed admin & worker API-key auth, rate limiting, sanitized production errors).

## Local Development & Tests
```bash
pip install -r requirements.txt
pytest tests/ -v
python run.py
```

See [docs/phase-1/](docs/phase-1/) and [docs/phase-2/](docs/phase-2/) for complete architecture, migration, deployment, and test documentation.
