# Phase 7 Discovery Report — Complete Platform Audit (Phases 1–6)

**Audit Date:** 2026-12-27 (IST)  
**Repository HEAD:** `0e29af8` (`main`, live on GitHub & Vercel)  
**Live Database:** Neon PostgreSQL (`alembic_version = 0005_phase6_accountability`)  
**Status:** Stage 1 Discovery **ONLY** — zero Phase 7 implementation changes made.

---

## 1. Existing Application Architecture

| Layer | Technology | Current State |
|---|---|---|
| Frontend & Main Web App | Flask 3.1 + Jinja2 + Lightweight Charts 4.1.3 (Vercel) | 3 active pages: `/` (`dashboard.html`, 60 KB), `/bot` (`bot.html`, 305 KB), `/ai-lab` (`ai_lab.html`, 24 KB), plus `base.html` (31 KB) |
| Quant / ML / Intelligence | Python 3.13 (`quant/features`, `quant/models`, `quant/intelligence`, `quant/accountability`) | Runs **locally** (kept out of Vercel serverless via `requirements-ml.txt`) |
| Background Data Collection | Local Windows worker (`start_market_worker.bat`) | Free laptop runtime (user chose laptop over paid Railway `$5/mo`) |
| API Layer | Flask REST (`app/routes/api.py`) + Auth-protected FastAPI (`app/fastapi_app.py`) | Both live; FastAPI protects worker/admin routes with `X-API-Key` |
| Persistent Database | Neon PostgreSQL (`0005_phase6_accountability`) | All Phases 2–6 tables migrated cleanly and live |
| Documentation | `docs/phase-1/` → `docs/phase-6/` | **91 total docs** (`12 + 12 + 17 + 17 + 16 + 17`) |

---

## 2. Live Neon PostgreSQL State

| Table | Live Rows |
|---|---:|
| `stock_master` | 50 |
| `sector_master` | 11 |
| `historical_candles` | 39,991 |
| `market_indices` | 5,614 |
| `model_registry` | 3 (`VALIDATION` / `PRACTICE_ONLY`) |
| `model_predictions` | 150 (`50 × 3` horizons) |
| `ensemble_registry` | 3 |
| `opportunity_rankings` | 150 |
| `market_regime_history` | 1 (`TRANSITION`) |
| `model_health_history` | 3 (`INSUFFICIENT_DATA`) |
| `prediction_outcomes` | 0 |
| `retraining_requests` | 0 |
| `paper_trade_records` | 0 |
| `accountability_audit_log` | 0 |
| `model_drift_events` | 0 |

---

## 3. Working Functionality vs. Incomplete Functionality

### Working Today (59/59 automated tests passing)
- **Trading Terminal (`/`):** Live charts, paper orders, watchlist, Ctrl+K search, theme toggle.
- **Alpha AI (`/bot`):** Paper trading engine, dry-run AI scan, daily Excel export.
- **AI Lab (`/ai-lab`):** Practice banner, 50-stock `1h`/`2h`/`3h` guesses, Market Regime, Model Health, Phase 5 Cost-Aware Ranking, Agreement %, Quality Score (0–100), NO-TRADE reason codes, Phase 4 vs 5 comparison, and Phase 6 Accountability summary card.
- **Quant Backends:** `quant/features/`, `quant/models/`, `quant/intelligence/`, `quant/accountability/`.

### Incomplete / Missing UI Sections for Phase 7 Unified Platform
1. **Market Intelligence view** (index cards, breadth ratios, sector strength rankings from live Neon data).
2. **Risk Analysis view** (interactive **Position-Risk Calculator** with stop-loss, target, capital %, risk/reward, and realistic Zerodha/NSE intraday charges + volatility/concentration warnings).
3. **Data Health & System Monitoring view** (live provider status, candle freshness, missing/duplicate/stale counts, pipeline statuses — reading real Neon tables, never fake green lights).
4. **Unified Navigation / Tabs** connecting Overview, Terminal (`/`), Alpha (`bot`), AI Lab (`/ai-lab`), Market Intelligence, Risk Analysis, and Data Health cleanly in `base.html`.
5. **Real-world fundamentals & notifications:** **Not connected** (no reliable fundamental data API or email/SMS provider configured — must be clearly labeled unavailable rather than faked).

---

## 4. Key UI, Performance, Security & Deployment Notes

- **UI/UX:** `bot.html` is large (`305 KB`) while `/ai-lab` is clean and fast (`24 KB`). Adding lightweight, focused pages (`/market`, `/risk`, `/data-health`) avoids bloating `bot.html` or slowing `/`.
- **Performance:** All Vercel Flask endpoints query Neon PostgreSQL directly with lightweight SQLAlchemy reads — zero `scikit-learn`/`lightgbm`/`pyarrow` on Vercel serverless.
- **Security:** FastAPI endpoints require `X-API-Key`; Flask `/api/ai-lab/*` read endpoints are intentionally read-only and expose zero secrets or stack traces.
- **Deployment Reality:** **No paid Railway server exists** — heavy training/backtests/outcome matching run locally on the user's laptop (`start_market_worker.bat`), pushing snapshots to Neon PostgreSQL for Vercel to display.
- **Data Depth Blocker:** Still only **5 IST trading days** of real 5m candles (`2026-12-18` → `2026-12-24`).

---

## 5. Recommended Safe Phase 7 Integration Plan (Additive Only)

If approved, Phase 7 will keep `/`, `/bot`, and `/ai-lab` completely working and add:
1. **`/market` — Market Intelligence** (real Neon `market_indices`, `stock_master`/`sector_master`, `market_regime_history`, breadth & sector ranking).
2. **`/risk` — Risk Analysis & Position-Risk Calculator** (transparent client/server math with realistic NSE intraday costs, R:R, capital %, stop-loss loss, concentration warnings).
3. **`/data-health` — Data Health & System Monitoring** (real Neon candle counts, latest UTC/IST timestamps, freshness age, model/outcome/worker status — explicitly showing stale/waiting states).
4. **Clean left-sidebar + mobile nav links** in `base.html` grouping Trade, Bots, and Research cleanly.
5. **Automated tests** covering all new endpoints, financial risk math, and full Phases 1–7 regression + **20 docs** under `docs/phase-7/`.
6. **Zero fake data:** Unavailable integrations (fundamentals, live broker orders, email alerts) will be clearly marked *Not Connected*.

---

## 6. Approval Required

Phase 7 Stage 1 Discovery is complete. **No implementation code, migrations, or production data were modified.**

- **Option A:** Approve proceeding with **Phase 7 integration** (additive `/market`, `/risk`, `/data-health` pages + real Neon APIs + transparent financial risk calculator + nav polish + tests + 20 docs, zero fake data and zero live trading).
- **Option B:** Keep the current site as-is (`/` + `/bot` + `/ai-lab`) and focus only on collecting **30–90+ trading days** of data first.
