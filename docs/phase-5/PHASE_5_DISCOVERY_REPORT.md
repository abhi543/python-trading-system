# Phase 5 Discovery Report — Phases 1–4 Live Audit

**Audit Date:** 2026-12-26 (IST)  
**Repository HEAD:** `17e9698` (`main` branch, pushed to `origin/main` & Vercel)  
**Live Database:** Neon PostgreSQL (`alembic_version = 0003_phase4_models`)  
**Status:** Stage 1 Discovery **ONLY** — no Phase 5 implementation code has been written.

---

## 1. Documentation & Repo State Verified

| Phase | Folder | Docs Present | Latest Relevant Commit |
|---|---|---:|---|
| Phase 1 | `docs/phase-1/` | 12 | `a1c943a` |
| Phase 2 | `docs/phase-2/` | 12 | `ac2f05c` |
| Phase 3 | `docs/phase-3/` | 17 | `7ad0028` |
| Phase 4 | `docs/phase-4/` | 17 | `bee1890` |
| AI Lab UI | `/ai-lab` + `/api/ai-lab/overview` | live | `17e9698` |

---

## 2. Live Neon PostgreSQL Table Audit

| Table | Live Row Count | Notes |
|---|---:|---|
| `stock_master` | 50 | All 50 NSE Nifty stocks |
| `sector_master` | 11 | Sector mapping |
| `historical_candles` | 39,991 | Real validated Yahoo Finance candles |
| `market_indices` | 5,614 | Index context (`^NSEI`, `^NSEBANK`, etc.) |
| `ai_prediction_logs` | 0 | Legacy Alpha AI dry-run log table (empty) |
| `model_registry` | 3 | `phase4-{1h,2h,3h}-nifty50_v1` (all `VALIDATION` / `PRACTICE_ONLY`) |
| `model_training_runs` | 0 | Not yet populated by `publish_to_db.py` |
| `model_artifacts` | 3 | SHA-256 checksums for the 3 saved bundles |
| `model_predictions` | 150 | Latest snapshot (`50 stocks × 3 horizons`, all `1h` = `NO_TRADE`) |
| `model_evaluation_results` | 3 | Full comparison JSON per horizon (`1h`, `2h`, `3h`) |
| `prediction_outcomes` | 0 | **No realized outcomes verified yet** |

---

## 3. Local Phase 3 & Phase 4 Artifacts Verified

- **Dataset:** `data/datasets/nifty50_v1/`
  - `features.parquet` (`35.38 MB`, `18,750` rows × `299` columns, **5 IST trading days**: `2026-12-18` → `2026-12-24`)
  - `labels.parquet` (`1.25 MB`, `56,250` rows across `1h`, `2h`, `3h`)
  - `manifest.json` (`2.2 KB`)
- **Models:** `data/models/`
  - `bundle_1h_nifty50_v1.joblib` (`8.2 KB`) — winner by val log-loss: `baseline_class_freq` + `baseline_zero_return`
  - `bundle_2h_nifty50_v1.joblib` (`21.2 KB`) — winner by val log-loss: `logistic_regression` + `baseline_zero_return`
  - `bundle_3h_nifty50_v1.joblib` (`980.9 KB`) — winner by val log-loss: `lightgbm_direction` + `baseline_zero_return`
  - `evaluation_nifty50_v1.json` (`44.3 KB`)

---

## 4. Phase 5 Ten-Point Verification Checklist

| # | Question | Verified Status | Honest Finding |
|---|---|---|---|
| 1 | Are multiple models available? | **PARTIAL** | All 5 direction models (`baseline_majority`, `baseline_class_freq`, `logistic_regression`, `lightgbm_direction`, `random_forest`) and 3 quantile models (`baseline_zero_return`, `ridge_regression`, `lightgbm_quantile`) are implemented and evaluated, **but `quant/models/train.py` currently serializes only the single winning bundle per horizon**, not all individual candidate models. Ensembling requires saving all candidate models per horizon. |
| 2 | Are all three forecasting horizons working? | **YES** | `1h`, `2h`, and `3h` all train, evaluate, calibrate, serialize, and publish cleanly. |
| 3 | Are out-of-sample predictions stored? | **PARTIAL** | Latest `150` predictions (`50 × 3`) are stored in Neon `model_predictions`. Multi-day historical prediction series do **not** exist yet. |
| 4 | Are probabilities calibrated? | **YES** | `TemperatureCalibrator` is fitted strictly on held-out `val` split and saved inside each bundle. |
| 5 | Are Q10/Q50/Q90 predictions available? | **YES** | Monotonic `Q10 ≤ Q50 ≤ Q90` enforced on every quantile model and stored in `model_predictions`. |
| 6 | Are prediction outcomes being recorded? | **NO (0 rows)** | `prediction_outcomes` table exists on Neon (`0` rows), **but no automated outcome-matching job has been built yet.** |
| 7 | Are there enough historical predictions to evaluate ensemble performance? | **NO (Blocker)** | Only **5 IST trading days** of candles and **1 snapshot** of `150` predictions exist. On this 5-day window, simple baselines beat or tie every ML model out-of-sample. |
| 8 | Are model versions reproducible? | **YES** | Deterministic seeds (`random_state=42`), dataset version (`nifty50_v1`), feature version (`v1.0.0`), and SHA-256 artifact checksums. |
| 9 | Are model evaluation results persistent? | **YES** | Stored in Neon `model_evaluation_results` (`3` rows) and locally in `data/models/evaluation_nifty50_v1.json`. |
| 10 | Is the NO-TRADE logic operational? | **YES** | `NoTradeEngine` correctly classified all `50/50` `1h` predictions as `NO_TRADE` on the 5-day dataset. |

---

## 5. Key Blockers & Risks for Phase 5

1. **CRITICAL — Insufficient History (5 Trading Days):**
   - You **cannot** meaningfully prove that an ensemble, regime-aware selector, or drift monitor improves out-of-sample accuracy on 5 trading days of data (where `3h` only had `182` unique timestamps).
   - *Mitigation:* Build Phase 5 **infrastructure** with strict unit/leakage tests and honest `INSUFFICIENT_DATA` / `VALIDATION` defaults, never auto-promoting any ensemble until **30–90+ trading days** accumulate via `start_market_worker.bat`.
2. **Ensemble Artifact Gap in `quant/models/train.py`:**
   - Phase 4 currently saves only the single best direction/quantile model per horizon (`bundle_{h}_{dataset_version}.joblib`). To combine Logistic Regression + LightGBM + Random Forest + Ridge in a real ensemble, Stage 2 must save **all** validated candidate models (or an ensemble-ready multi-model bundle) per horizon.
3. **Zero Realized Outcomes (`prediction_outcomes = 0`):**
   - Stage 11 must implement an immutable outcome-matcher job that pairs historical `model_predictions` with completed future candles once `1h` / `2h` / `3h` bars close.
4. **Deployment Split (Vercel vs. Laptop Worker):**
   - Heavy ML / pandas / scikit-learn / LightGBM code runs **locally** (no paid Railway service is active). The Vercel Flask app remains lightweight and reads pre-computed intelligence directly from **Neon PostgreSQL** (same clean pattern used by `/ai-lab`).
5. **Empty `model_training_runs` Table:**
   - `publish_to_db.py` populates `model_registry`, `model_artifacts`, `model_evaluation_results`, and `model_predictions`, but does not yet insert `model_training_runs` rows.

---

## 6. Recommended Safe Phase 5 Architecture (If Approved)

1. Save **all** candidate models per horizon in `quant/models/train.py` (additive change, zero breaking impact).
2. Add `quant/intelligence/` package (`ensemble.py`, `disagreement.py`, `regime_detector.py`, `model_selector.py`, `quality_scorer.py`, `opportunity_ranker.py`, `no_trade.py`, `drift_monitor.py`, `accountability.py`, `pipeline.py`).
3. Add additive Alembic migration `0004_phase5_intelligence.py` for `ensemble_registry`, `ensemble_weights`, `market_regime_history`, `prediction_quality_history`, `opportunity_rankings`, `model_health_history`, `model_health_events`, `ensemble_evaluation_results`.
4. Expose secured FastAPI endpoints (`/api/intelligence/*`) + lightweight Neon-backed Flask read endpoints powering `/ai-lab` upgrades (regime badge, ensemble agreement, quality score, cost-aware ranking, accountability).
5. Enforce honest comparative backtesting (**Phase 4 best single model vs. simple ensemble vs. weighted ensemble vs. regime-aware ensemble**) — defaulting to `VALIDATION` / `INSUFFICIENT_DATA` and **never auto-promoting** until out-of-sample evidence justifies it.

---

## 7. Approval Required

Phase 5 Stage 1 is complete. **No implementation code, migrations, or production data have been modified.**  
Please confirm how you would like to proceed:
- **Option A:** Approve proceeding with **Phase 5 Stages 2–15** in controlled steps (building and testing the full intelligence layer now, keeping everything strictly in `PRACTICE / VALIDATION` mode with honest metrics until 30–90+ days of data accumulate).
- **Option B:** Pause Phase 5 code changes until your laptop worker (`start_market_worker.bat`) collects **30+ trading days** of real candles first.
