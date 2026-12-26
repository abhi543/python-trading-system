# Project Audit — ALGO-TRADE Pro (`python-trading-system`)

> **Phase 1 Scope:** Read-only discovery and architecture audit. No code, schema, credentials, or deployment configuration was modified.

## 1. Technology Stack (Measured from Local Environment & Repo)

| Layer | Technology | Version / Details |
|---|---|---|
| Language | Python | `3.13.7` (local `venv`), `requires-python >= 3.10` in `pyproject.toml` |
| Backend Framework | Flask | `3.1.3` (`Flask-SQLAlchemy 3.1.1`, `SQLAlchemy 2.1.8`) |
| Data / Math | pandas, numpy | `pandas 3.1.1`, `numpy 2.5.4` |
| HTTP / Export | requests, openpyxl | `requests 2.34.2`, `openpyxl 3.1.5` (note: `openpyxl` missing from `pyproject.toml`) |
| Frontend | Server-rendered Jinja2 HTML + Vanilla JS | No SPA framework (no React/Vue/Next.js) and no JS bundler |
| Styling | CSS Variables + Custom CSS | `app/static/css/tokens.css` (21 KB), `app/static/css/theme.css` (43 KB) |
| Charting & Icons | CDN libraries | `lightweight-charts@4.1.3`, `lucide@0.460.0`, `font-awesome@6.5.1`, Google Fonts (`Inter`, `JetBrains Mono`) |
| Database | SQLite (via SQLAlchemy) | Local: `trading.db` (139 KB); Vercel: `/tmp/trading.db` (ephemeral); optional `DATABASE_URL` |
| Market Data | Yahoo Finance v8 Chart API | Unofficial REST endpoint (`query1.finance.yahoo.com/v8/finance/chart/{symbol}`) |
| Auth | None | No user login, sessions, or API auth (only optional `CRON_SECRET` on `/api/bot/cron`) |
| Deployment | Vercel Python Serverless | `vercel.json` (`@vercel/python` -> `api/index.py`) + GitHub Actions cron |

## 2. Repository Directory Structure (Measured)

```text
Trading/
├── api/index.py                         # Vercel serverless WSGI entry
├── app/
│   ├── __init__.py                      # Flask app factory, DB init, safe SQLite ALTER migrations
│   ├── data/
│   │   ├── default_ai_signals.py        # Empty fallback payload
│   │   ├── latest_ai_signals.json       # Empty placeholder JSON
│   │   └── nse_2000_stocks.json         # 260 KB NSE universe metadata
│   ├── models/
│   │   ├── nse_stocks_list.py           # 205 KB Python NSE stock metadata
│   │   ├── nse_universe.py              # Universe loaders (NSE 2000, Top 200 turnover)
│   │   └── trading.py                   # 11 SQLAlchemy ORM models
│   ├── routes/
│   │   ├── api.py                       # 30 REST endpoints under /api/*
│   │   └── views.py                     # 4 page/health routes (/, /bot, /debug-env, /health)
│   ├── services/
│   │   ├── ai_prediction_learner.py     # Prediction log, verification, calibration loop
│   │   ├── ai_predictor.py              # Pure-NumPy Ridge Regression 30-60m predictor
│   │   ├── alpha_learner.py             # Trade-level contextual bandit + 5-day streak
│   │   ├── alpha_report.py              # Daily Excel (.xlsx) exporter
│   │   ├── bot.py                       # Alpha intraday paper-trading engine (142 KB)
│   │   ├── market_data.py               # Yahoo Finance v8 client + 20s in-memory cache
│   │   ├── paper_trader.py              # PaperTradingEngine & TerminalPaperTradingEngine
│   │   └── reversal_123.py              # 1-2-3 reversal pattern engine (legacy strategy)
│   ├── static/css/
│   │   ├── theme.css                    # 43 KB legacy/component styles
│   │   └── tokens.css                   # 21 KB design tokens & global shell layout
│   └── templates/
│       ├── base.html                    # 30 KB global shell, topbar, sidebar, modals
│       ├── bot.html                     # 305 KB Alpha AI desk UI + inline JS
│       └── dashboard.html               # 60 KB Terminal workstation UI + inline JS
├── .github/workflows/bot-cron.yml       # Every-5-min curl trigger to /api/bot/cron
├── config.py                            # Config class & get_database_uri()
├── pyproject.toml                       # Project metadata (missing openpyxl)
├── README.md                            # Updated app documentation
├── requirements.txt                     # Active Python dependencies
├── run.py                               # Local dev entrypoint & error handlers
├── trading.db                           # Local SQLite database (139 KB)
└── vercel.json                          # Vercel routing & 2 weekday cron schedules
```

## 3. Environment Variable Dependencies (Names Only — No Values Inspected)

| Variable | Where Used | Default / Fallback |
|---|---|---|
| `DATABASE_URL` | `config.py` | Falls back to `/tmp/trading.db` on serverless, `trading.db` locally |
| `SECRET_KEY` | `config.py` | Hardcoded insecure default `'trading-system-secret-key-change-me'` |
| `INITIAL_CASH` | `config.py` | `50000.0` (Terminal wallet seed) |
| `ALPHA_INITIAL_CASH` | `app/__init__.py` | `20000.0` (not defined in `Config`; falls back to `20000.0`) |
| `CRON_SECRET` | `app/routes/api.py` (`/api/bot/cron`) | Optional; when unset, endpoint is unauthenticated |
| `PORT` | `run.py` | `5000` |
| `VERCEL`, `VERCEL_ENV`, `VERCEL_REGION`, `AWS_LAMBDA_FUNCTION_NAME`, `LAMBDA_TASK_ROOT` | `config.py`, `run.py`, `views.py` | Serverless detection flags |

## 4. Scheduled Jobs & External Integrations

- **Vercel Crons (`vercel.json`)**: `45 3 * * 1-5` UTC (09:15 IST) and `35 9 * * 1-5` UTC (15:05 IST) -> `GET /api/bot/cron`.
- **GitHub Actions (`.github/workflows/bot-cron.yml`)**: `*/5 * * * *` (24/7, including weekends) -> `POST https://python-trading-system.vercel.app/api/bot/cron`. Sends no `Authorization` header.
- **External Data**: Yahoo Finance v8 Chart JSON endpoint only (no Zerodha/Upstox live SDK connected).

## 5. Logging & Error-Handling Mechanisms

- `run.py` catches unhandled exceptions and returns full `traceback.format_exc()` in HTTP 500 plain-text responses.
- `app/__init__.py` wraps DB initialization in `try/except`, logging a warning without failing startup.
- Most service helpers (`ai_prediction_learner.py`, `alpha_report.py`, `market_data.py`) swallow exceptions silently or return fallback dicts/empty lists — **no structured logging, metrics, or alerting exists**.

## 6. Feature Inventory & Status Classification

| Feature | Status | Evidence / Notes |
|---|---|---|
| Terminal (`/`) UI, Lightweight Charts, overlays | **Working** | Renders `200`, calls `/api/quote/*`, `/api/candles/*`, `/api/nse/stocks` |
| Terminal manual paper trading & isolated wallet | **Working** | `TerminalPaperTradingEngine` + `/api/terminal/*` |
| Terminal AI Future Forecast Card (30m/60m) | **Working** | Calls `/api/ai/predict/<symbol>?horizon=30\|60` |
| Alpha AI desk (`/bot`) UI & dry-run scan | **Working** | `POST /api/bot/ai-scan-dry-run` scans 12 stocks & logs to `AIPredictionLog` |
| Alpha 09:15–15:00 IST auto-schedule & 3 PM square-off | **Partially working** | Logic exists in `bot.py` & `api.py`, but depends on cron calls and ephemeral `/tmp` state on Vercel |
| Per-stock AI Prediction (`AIFuturePredictor`) | **Working** | Pure-NumPy Ridge Regression on 5d×5m bars (single-stock, **not** shared global 50-stock model) |
| Prediction Learning Loop (`AIPredictionLearner`) | **Partially working** | Logs & verifies locally in `trading.db`; **loses history on Vercel** due to ephemeral `/tmp/trading.db` |
| Daily Excel report export (`/api/bot/daily-report/excel`) | **Requires verification** | Works locally via `openpyxl`; `/tmp` files are ephemeral on Vercel |
| 5-Day Profit Streak & Contextual Bandit (`AlphaLearner`) | **Partially working** | Implemented; requires persistent DB across days to be meaningful |
| Shared Global 50-Stock ML (1h/2h/3h, Q10/Q50/Q90) | **Not implemented** | Target of future phases |
| Official NSE / Broker real-time feed & order-book depth | **Not implemented** | Currently uses unofficial Yahoo Finance v8 only |
| Authentication / RBAC / Rate limiting | **Not implemented** | All endpoints open by default |
| Structured logging / Prometheus / Alerting | **Not implemented** | Print/warning logs only |

## 7. Known Gaps & Inspection Limits

- Live production Vercel environment variables, deployment logs, and GitHub Actions run history were **not** inspected (only repo files and public `/health` were accessible in earlier sessions).
- Production `trading.db` contents on Vercel `/tmp` cannot be inspected from local workspace.
