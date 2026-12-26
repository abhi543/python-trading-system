# Backend & API Audit — ALGO-TRADE Pro

## 1. Current Request Processing Flow

1. Incoming HTTP request hits Vercel serverless (`api/index.py` -> `run.py` -> `app/__init__.py:create_app()`).
2. Flask routes request to `views_bp` (`app/routes/views.py`) or `api_bp` (`app/routes/api.py`, prefixed `/api`).
3. **All calculations run synchronously inside the Flask backend** (Python/pandas/NumPy), except minor display formatting and localStorage caching in the browser.
4. Market data is fetched live from Yahoo Finance v8 Chart API (`timeout=4`s per HTTP call) inside `MarketDataService._fetch_chart_data()`.
5. Results are persisted to SQLite (`trading.db` locally, ephemeral `/tmp/trading.db` on Vercel) and returned as JSON.

## 2. Complete Current API Inventory (30 Endpoints in `app/routes/api.py`)

| Group | Route | Methods | Auth | Notes |
|---|---|---|---|---|
| Market Data | `/api/quote/<symbol>` | GET | None | Yahoo Finance v8 single quote |
| Market Data | `/api/candles/<symbol>` | GET | None | OHLCV candles (`period`, `interval`) |
| Market Data | `/api/nse/stocks` | GET | None | Searches local NSE 2000 list |
| Market Data | `/api/nse/top-turnover` | GET | None | Top turnover symbols |
| Terminal | `/api/terminal/portfolio` | GET, POST | None | Isolated ₹50k wallet & positions |
| Terminal | `/api/terminal/order` | POST | None | Executes manual paper order |
| Terminal | `/api/terminal/exit-all` | POST | None | Squares off Terminal positions |
| Terminal | `/api/terminal/trades` | GET | None | Terminal trade history |
| Terminal | `/api/terminal/reset` | POST | None | Resets Terminal wallet/positions |
| Alpha / Legacy | `/api/order` | POST | None | Alpha paper order |
| Alpha / Legacy | `/api/trades` | GET | None | Alpha trade history |
| Alpha / Legacy | `/api/trades/daily-calendar` | GET, POST | None | Daily IST P&L calendar |
| Alpha / Legacy | `/api/complete-reset` | POST | None | Wipes positions & resets wallet |
| Alpha / Legacy | `/api/reset-account` | POST | None | Resets account balance |
| Alpha / Legacy | `/api/positions/exit-all` | POST | None | Squares off Alpha positions |
| Alpha / Legacy | `/api/positions/update-sl-tp` | POST | None | Updates SL/TP on Alpha position |
| Bot Control | `/api/bot/overview` | GET, POST | None | Consolidated Alpha status + `ai_forecasts` |
| Bot Control | `/api/bot/start`, `/stop`, `/stop-all` | POST | None | Start/stop Alpha bot |
| Bot Control | `/api/bot/config` | POST | None | Updates Alpha config in memory/JSON |
| Bot Control | `/api/bot/tick` | POST | None | Runs single evaluation cycle |
| Bot Control | `/api/bot/cron` | GET, POST | Optional `CRON_SECRET` | Scheduled trigger + 3 PM Excel export |
| Bot Control | `/api/bot/reset-and-restart` | POST | None | Resets & restarts Alpha |
| Bot Control | `/api/bot/session-report` | GET, POST, DELETE | None | Session metrics & history |
| Bot Control | `/api/bot/ai-signals` | GET, POST, DELETE | None | External AI signal store |
| Bot Control | `/api/bot/daily-report/excel` | GET | None | Generates & downloads `.xlsx` |
| Bot Control | `/api/bot/learning-stats` | GET | None | `AlphaLearner` + `AIPredictionLearner` |
| AI Forecast | `/api/ai/predict/<symbol>` | GET | None | 30–60m Ridge forecast (`horizon=30\|60`) |
| AI Forecast | `/api/bot/ai-scan-dry-run` | POST | None | Parallel 12-stock dry-run scan (`max_workers=6`) |

## 3. Caching, Timeouts & Failure Handling

- **HTTP Timeouts**: `MarketDataService._session.get(url, timeout=4)` uses a `4s` timeout with a single `.NS` suffix fallback (`8s` worst-case per stock).
- **Caching**:
  - `MarketDataService._CHART_CACHE`: In-memory dict, `20s` TTL (not shared across Vercel serverless instances).
  - `AIFuturePredictor._CACHE`: In-memory dict, `45s` TTL, max 250 entries (also per-instance only).
- **Batch Processing**: Only `bot_ai_scan_dry_run()` uses `ThreadPoolExecutor(max_workers=6)` for 12 stocks; there is **no persistent job queue or worker**.
- **Failure Handling**: Yahoo timeouts/429s fall back to empty lists or `{"error": ...}`; `AIPredictionLearner` wraps DB calls in broad `try/except` blocks (note: worker threads lack Flask `app_context`, which caused an earlier silent bug until fixed on the main thread).

## 4. Bottlenecks for Forecasting All 50 Nifty Stocks Every 5 Minutes

| Risk | Why It Fails on Current Architecture |
|---|---|
| **Serverless cold starts & timeouts** | 50 stocks × live Yahoo HTTP fetches (up to 4–8s each) risks hitting Vercel function timeouts and rate-limiting (HTTP 429). |
| **Per-instance in-memory cache** | Serverless instances don't share `_CHART_CACHE` or `_CACHE`, multiplying Yahoo API calls across concurrent dashboard users. |
| **Ephemeral SQLite (`/tmp/trading.db`)** | Prediction logs, verification outcomes, and model state disappear whenever containers recycle or redeploy. |
| **Per-stock on-the-fly training** | Refitting a separate model per stock on every request cannot support shared global LightGBM/XGBoost models or 1h/2h/3h quantile ensembles. |
| **Thread-local Flask app context** | Calling SQLAlchemy inside `ThreadPoolExecutor` worker threads fails without explicit `with app.app_context():`. |
| **No async / OpenAPI / Pydantic** | Flask lacks native OpenAPI schema generation and strict request/response validation suited for an institutional API. |

## 5. Backend Improvement Recommendations (For Phases 2–4)

1. Introduce a **dedicated persistent Python + FastAPI backend** (separate from Vercel frontend) for ingestion, feature engineering, ML inference, and forecasting APIs.
2. Move all 50-stock 5-minute ingestion and forecasting into a **persistent scheduled worker** writing results to **PostgreSQL/TimescaleDB** and caching hot snapshots in **Redis**.
3. Serve dashboard requests **only from precomputed DB/Redis snapshots** (never triggering live Yahoo Finance scrapes per user request).
4. Add structured JSON logging, retry/backoff with circuit breakers for market data feeds, and explicit request/response validation via Pydantic v2.
