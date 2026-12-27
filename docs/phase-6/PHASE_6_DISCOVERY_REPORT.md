# Phase 6 Discovery Report — Phases 1–5 Live Audit

**Audit Date:** 2026-12-27 (IST)  
**Repository HEAD:** `ef6cb48` (`main`, pushed to `origin/main` & Vercel)  
**Live Database:** Neon PostgreSQL (`alembic_version = 0004_phase5_intelligence`)  
**Status:** Stage 1 Discovery **ONLY** — zero Phase 6 implementation code or migrations written.

---

## 1. Documentation & Repo State Verified

| Phase | Folder | Docs Present | Latest Commit |
|---|---|---:|---|
| Phase 1 | `docs/phase-1/` | 12 | `a1c943a` |
| Phase 2 | `docs/phase-2/` | 12 | `ac2f05c` |
| Phase 3 | `docs/phase-3/` | 17 | `7ad0028` |
| Phase 4 | `docs/phase-4/` | 17 | `bee1890` |
| Phase 5 | `docs/phase-5/` | 16 | `ef6cb48` |

---

## 2. Live Neon PostgreSQL Table Audit

| Table | Live Rows | Notes |
|---|---:|---|
| `stock_master` | 50 | All 50 NSE Nifty stocks |
| `sector_master` | 11 | Sector mapping |
| `historical_candles` | 39,991 | Real Yahoo Finance candles |
| `market_indices` | 5,614 | Index context |
| `model_registry` | 3 | `phase4-{1h,2h,3h}-nifty50_v1` (`VALIDATION` / `PRACTICE_ONLY`) |
| `model_training_runs` | 0 | **Not yet populated** |
| `model_artifacts` | 3 | SHA-256 checksums saved |
| `model_predictions` | 150 | Latest snapshot (`50 × 3`) |
| `model_evaluation_results` | 3 | Horizon comparisons |
| `prediction_outcomes` | 0 | **No matched outcomes yet** |
| `ensemble_registry` | 3 | `phase5-ens-{1h,2h,3h}-nifty50_v1` |
| `ensemble_weights` | 12 | Validation-only weights (4 members × 3 horizons) |
| `market_regime_history` | 1 | `TRANSITION` (`conf=0.45`) |
| `prediction_quality_history` | 150 | 0–100 reliability evidence scores |
| `opportunity_rankings` | 150 | Cost-aware rankings (`50 × 3`, all `NO_TRADE`) |
| `model_health_history` | 3 | All `INSUFFICIENT_DATA` |
| `model_health_events` | 0 | No warnings/degradations triggered yet |
| `ensemble_evaluation_results` | 9 | Phase 4 vs Phase 5 (3 strategies × 3 horizons) |

---

## 3. Ten-Point Phase 6 Verification Checklist

| # | Requirement | Status | Honest Finding |
|---|---|---|---|
| 1 | Individual model prediction logging | **PARTIAL** | `model_predictions` stores the winning Phase 4 model's forecast (`150` rows), not separate per-member rows for all 5 models. |
| 2 | Ensemble prediction logging | **YES** | `opportunity_rankings` (`150` rows), `ensemble_registry` (`3`), `ensemble_weights` (`12`) store ensemble outputs. |
| 3 | Prediction timestamps & reference prices | **YES** | UTC timestamps and `reference_price` (`Numeric(14,4)`) persisted on every row. |
| 4 | 1h, 2h, and 3h forecast horizons | **YES** | All 3 horizons working end-to-end. |
| 5 | Actual future outcome recording | **NO (0 rows)** | `quant/intelligence/accountability.py` exists (`match_due_prediction_outcomes`), **but has not been scheduled or run yet**, and lacks explicit `PENDING` / `INVALID_DATA` / `MISSING_OUTCOME` statuses and MFE/MAE tracking. |
| 6 | Model version tracking | **YES** | `model_id`, `model_version`, `feature_version`, and SHA-256 checksums tracked. |
| 7 | Historical probability calibration | **PARTIAL** | `TemperatureCalibrator` runs during training, **but rolling calibration monitoring / recalibration history does not exist yet.** |
| 8 | Prediction-performance metrics | **YES** | Accuracy, precision/recall/F1, Brier, log-loss, ECE, MAE, RMSE, quantile coverage, and cost-adjusted expectancy all implemented. |
| 9 | Model drift monitoring | **PARTIAL** | `quant/intelligence/drift_monitor.py` supports PSI feature drift + log-loss/coverage checks, **but lacks KS-test, prediction-drift distribution tracking, and concept-drift rolling monitors.** |
| 10 | Retraining capability | **PARTIAL** | Manual `quant/models/train.py` works, **but no retraining triggers, `retraining_requests`, champion/challenger promotion workflow, historical replay engine, or virtual paper-performance ledger exist yet.** |

---

## 4. Key Gaps & Blockers

1. **CRITICAL — Only 5 Trading Days of Real Market Data:**
   - Rolling calibration, concept drift, NO-TRADE evaluation, champion/challenger promotion, and paper profitability **cannot** be meaningfully validated on 5 days of history. Every metric must display explicit sample counts and `INSUFFICIENT_DATA` where appropriate.
2. **Outcome Matcher Needs Hardening:**
   - Existing `accountability.py` should add explicit statuses (`PENDING`, `COMPLETED`, `INVALID_DATA`, `MISSING_OUTCOME`, `CANCELLED_WITH_REASON`), IST session checks, MFE/MAE, and idempotent audit events.
3. **Missing Continuous Learning & Replay Modules:**
   - `quant/accountability/` package needed for: `outcome_matcher.py`, `evaluator.py`, `calibration_monitor.py`, `no_trade_audit.py`, `drift_engine.py`, `retraining_engine.py`, `champion_challenger.py`, `replay_engine.py`, `paper_tracker.py`.
4. **Database Schema Additions (`0005_phase6_accountability`):**
   - Reuse existing `prediction_outcomes`, `model_health_history`, `model_predictions`.
   - Add: `prediction_evaluation_history`, `model_performance_snapshots`, `model_drift_events`, `retraining_requests`, `training_run_history`, `model_promotion_history`, `historical_replay_runs`, `paper_trade_records`, `paper_portfolio_snapshots`, `accountability_audit_log`.
5. **Deployment Split (Vercel vs. Laptop Worker):**
   - No paid Railway server is active; heavy jobs run locally via `start_market_worker.bat` / CLI, while Vercel Flask serves lightweight read-only accountability dashboards straight from Neon PostgreSQL.

---

## 5. Approval Required

Phase 6 Stage 1 Discovery is complete. **No implementation code, migrations, or production data were modified.**

- **Option A:** Approve proceeding with **Phase 6 (Stages 2–15)** — building the full immutable accountability, drift, champion/challenger, replay, and virtual paper-performance engine now, strictly in **`PRACTICE / VALIDATION`** mode with `INSUFFICIENT_DATA` safeguards and zero auto-promotion or live trading.
- **Option B:** Pause Phase 6 implementation until your laptop worker (`start_market_worker.bat`) collects **30+ trading days** of real market data first.
