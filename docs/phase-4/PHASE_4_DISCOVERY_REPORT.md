# Phase 4 — Stage 1 Discovery & Feasibility Report

> **Strictly Stage 1 (Read-Only).** No model code, migrations, or dependencies were modified.

## 1. Verification Checklist (10/10 Measured Live)

| # | Check | Status | Measured Evidence |
|---|---|---|---|
| 1 | PostgreSQL connected & persistent? | **YES** | Neon PostgreSQL (`neon-orange-lamp`), `{'connected': True, 'dialect': 'postgresql'}` |
| 2 | Historical candles stored correctly? | **YES** | `historical_candles`: **`39,991`** rows; `market_indices`: **`5,614`** rows (total **`45,605`**) |
| 3 | All 50 Nifty stocks available? | **YES** | `stock_master`: **`50`** rows; `sector_master`: **`11`** rows; `nifty50_v1` covers all `50/50` |
| 4 | Historical features generated? | **YES** | `data/datasets/nifty50_v1/features.parquet`: **`18,750` rows × `299` cols**, `validation.passed = True` |
| 5 | `1h`, `2h`, `3h` training labels available? | **YES** | `labels.parquet`: **`56,250` rows** (`1h`: `15,100` valid, `2h`: `12,100` valid, `3h`: `9,100` valid) |
| 6 | Timestamps & availability correct? | **YES** | UTC internally, `Asia/Kolkata` sessions; HTF 1h→5m join uses `available_at_utc = htf_ts + 3600s` |
| 7 | Missing/incomplete candles handled? | **YES** | `CandleValidator` rejected invalid bars; `INCOMPLETE_HORIZON` bars excluded from intraday labels (no overnight bridging) |
| 8 | Sufficient history for production ML? | **LIMITED (5 days)** | Only **5 IST trading days** (`2026-12-18`, `21`, `22`, `23`, `24`) of `5m` bars exist so far — **enough to build/verify the full ML pipeline**, but **NOT enough for reliable live profitability claims** |
| 9 | Dataset reproducible? | **YES** | `data/datasets/nifty50_v1/manifest.json` records version, symbols, date range, and validation report |
| 10 | Existing prediction logs persistent? | **YES (0 rows yet)** | `ai_prediction_logs` table exists on Neon (`0` rows until Alpha runs live/dry-run on Neon) |

## 2. Label Class Balance (`data/datasets/nifty50_v1/labels.parquet`)

| Horizon | Total Rows | Valid Rows | Incomplete (End-of-Day) | `UP` | `NEUTRAL` | `DOWN` |
|---|---:|---:|---:|---:|---:|---:|
| **`1h` (12 bars)** | `18,750` | `15,100` | `3,650` | `4,368` | `5,517` | `5,215` |
| **`2h` (24 bars)** | `18,750` | `12,100` | `6,650` | `3,678` | `3,579` | `4,843` |
| **`3h` (36 bars)** | `18,750` | `9,100` | `9,650` | `2,617` | `2,636` | `3,847` |

## 3. Existing Code Reusable for Phase 4
- `quant/features/` — Complete Phase 3 feature & label pipeline (296+ features, zero leakage).
- `app/database.py` — Shared SQLAlchemy engine, transactional sessions, and idempotent `upsert_rows`.
- `app/fastapi_app.py` — Existing FastAPI service + `app/security.py` (PBKDF2 hashed admin & worker API-key auth).
- `app/models/trading.py` — Existing `AIPredictionLog` (preserve untouched; never destroy history).
- `app/services/paper_trader.py` — Zerodha-style NSE intraday transaction cost formulas (reusable for net-of-cost expectancy evaluation).

## 4. Missing Dependencies (Measured in `venv`)
Not yet installed:
- `scikit-learn` (`sklearn`): **False**
- `lightgbm`: **False**
- `xgboost`: **False**
- `scipy`: **False**
- `joblib`: **False**

## 5. Database Migration Requirements (`0003_phase4_models`)
Existing Neon tables (`13`): `ai_prediction_logs`, `alembic_version`, `feature_registry`, `historical_candles`, `market_features`, `market_indices`, `sector_master`, `statistical_features`, `stock_master`, `system_health`, `technical_features`, `training_labels`, `volume_features`.

New tables needed for Phase 4 (via Alembic `0003_phase4_models`, additive only):
- `model_registry`
- `model_training_runs`
- `model_artifacts`
- `model_predictions`
- `model_evaluation_results`
- `prediction_outcomes`

## 6. Deployment Note (Railway vs. Laptop)
- Phase 2 prepared `Dockerfile` and `railway.json`, **but Railway is NOT deployed** — the user runs the worker on their **Windows laptop** (`start_market_worker.bat`, ₹0/month) writing to **Neon PostgreSQL**, with the Flask UI on **Vercel**.
- All Phase 4 training & inference can run cleanly on CPU on the laptop without paying for Railway or GPUs.

## 7. Key Risks & Blockers
1. **Short historical window (5 days):** Only `5` trading days of `5m` bars (`2026-12-18` to `2026-12-24`). Out-of-sample walk-forward results on 5 days will be **noisy** — strongly recommend running a **60-day `5m` backfill** (Yahoo max) right before finalizing model comparisons, and clearly reporting small-sample uncertainty.
2. **Downward class skew:** In this 5-day window (`12/18–12/24`), `DOWN` outnumbers `UP` across all 3 horizons (`3h`: `3,847` DOWN vs `2,617` UP). Baseline class-frequency & class-imbalance handling are mandatory so models don't just guess `DOWN`.
3. **High-null warm-up features:** `sma_100/200`, `ema_100/200`, `ema_50_200_*` have `26%–54%` nulls over a 5-day window; drop or require 60-day backfill before using them.
4. **Constant features in 5-day sample:** `month` (`12`) and `xs_valid_count` (`50`) must be excluded from training inputs.
5. **No LightGBM/XGBoost installed yet:** Install `scikit-learn`, `scipy`, `joblib`, and `lightgbm` (or fallback `HistGradientBoosting` if incompatible) only after Stage 1 approval.

## 8. Feasibility Verdict
**FEASIBLE to build Stages 2–13 now** (CPU-only, modular, zero fabricated data). Model performance will be evaluated strictly honestly against simple baselines using purged walk-forward validation, with the 5-day sample limitation prominently flagged until longer history accumulates.
