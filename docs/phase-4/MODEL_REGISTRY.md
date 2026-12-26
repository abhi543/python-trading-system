# Model Registry — Phase 4

## Persistent Schema (Neon PostgreSQL)

Migration [0003_phase4_models.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/migrations/versions/0003_phase4_models.py) (applied cleanly to Neon PostgreSQL at head `0003_phase4_models`) creates 6 additive tables defined in [app/models/ml_models.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/app/models/ml_models.py):

| Table | Purpose |
|---|---|
| `model_registry` | Model identity, algorithm, horizon, dataset/feature version, status, approval metadata |
| `model_training_runs` | Reproducible training run logs, parameters, split dates, metrics, duration |
| `model_artifacts` | Serialized `.joblib` path, SHA-256 checksum, byte size, storage metadata |
| `model_predictions` | Per-symbol, per-horizon forecasts (`P(DOWN/NEUTRAL/UP)`, `Q10/Q50/Q90`, prices, decision status, `NO_TRADE` reason) |
| `model_evaluation_results` | Validation & out-of-sample test metrics per split/model |
| `prediction_outcomes` | Realized future return/direction outcomes joined once the horizon completes |

## Model Lifecycle Statuses

`EXPERIMENTAL` → `VALIDATION` → `APPROVED` → `PRODUCTION` → `RETIRED` (or `FAILED`)

## Governance Rules

1. Every trained artifact is saved with status **`VALIDATION`**, never auto-promoted to `PRODUCTION`.
2. Artifacts carry a **SHA-256 checksum** computed at save time.
3. Promotion to `PRODUCTION` requires an explicit authenticated admin call (`POST /api/models/promote`).
4. Previous `PRODUCTION` versions remain in the registry and on disk for instant rollback.
5. Existing Phase 1–3 tables (including `ai_prediction_logs`) are preserved untouched.
