# Railway Deployment Guide (Phase 2 — Day 7)

## Architecture
Both services deploy from the **same repository** (`abhi543/python-trading-system`) and **same `Dockerfile`**, with separate startup commands:

| Service | Replicas | Start Command |
|---|---|---|
| **Service A: FastAPI API** | 1+ | `uvicorn app.fastapi_app:app --host 0.0.0.0 --port ${PORT:-8000}` |
| **Service B: Ingestion Worker** | **1 (strictly)** | `python -m app.worker.scheduler` |

The existing **Flask UI stays on Vercel** (`https://python-trading-system.vercel.app/`).

## Required Environment Variables (Set in Railway Variables — Never Commit)
- `DATABASE_URL` — Neon PostgreSQL connection string
- `RAILWAY_ENVIRONMENT` — automatically set by Railway (enables production error sanitization & disables `/docs`)
- `SECRET_KEY` — strong random key
- `ADMIN_PASSWORD_HASH` — output of `python -c "from app.security import hash_secret; print(hash_secret('YOUR_PW'))"`
- `WORKER_API_KEY_HASH` (or `WORKER_API_KEY_HASHES` comma-separated for rotation)
- `ALLOWED_ORIGINS` — e.g. `https://python-trading-system.vercel.app,https://python-trading-system-iota.vercel.app`
- `MARKET_DATA_PROVIDER` — `yahoo_finance`
- `ARCHIVE_DIR` — persistent mounted volume path (or future S3/R2 sync)

## Health Checks & Rollback
- FastAPI health check path: `/health` (configured in `railway.json`).
- **Rollback:** Roll back deployment in Railway dashboard, and if rolling back DB schema run `alembic downgrade -1`.
- **Avoiding Duplicate Schedulers:** Once Railway Service B (`python -m app.worker.scheduler`) is confirmed live, disable the 24/7 `*/5 * * * *` trigger in `.github/workflows/bot-cron.yml` so there is only one ingestion scheduler.
