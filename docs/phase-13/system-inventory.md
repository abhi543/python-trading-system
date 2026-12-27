# System Inventory — Phase 13

**Audit Date:** 2026-12-27 (IST) · **HEAD:** `744cb16` · **Live URL:** `https://python-trading-system-iota.vercel.app` (`14/14` routes `HTTP 200`)

| Layer | Components | Status |
|---|---|---|
| Web Frontend | Flask + Jinja2 (`base.html`, `dashboard.html`, `bot.html` + `bot_clean.css`, `ai_lab.html`, `market.html`, `risk.html`, `data_health.html`, `adaptive.html`, `signals.html`, `execution.html`, `strategy.html`) | Live on Vercel |
| APIs | `app/routes/api.py` (Flask) + `app/fastapi_app.py` (auth-protected `X-API-Key`) | Live / Local |
| Database | Neon PostgreSQL (`alembic_version = 0005_phase6_accountability`) | Connected |
| Data Provider | Yahoo Finance (`YahooFinanceProvider`, delayed, no L2 depth) | Active via `start_market_worker.bat` |
| Broker | Zerodha Kite Connect | **NOT CONNECTED** (`live_broker_orders = DISABLED`) |
| Quant Packages | `quant/{features,models,intelligence,accountability,risk,adaptive,multifactor,execution,strategy}/` | All tested (`89/89` green) |
| Hosting | Vercel (Flask web) + Local Windows laptop worker (heavy ML/ingestion) | Zero paid Railway server active |
