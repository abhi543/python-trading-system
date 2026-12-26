# Performance Benchmarks — Phase 5

Measured locally on CPU (Windows, Python 3.13.7, `nifty50_v1` dataset):

| Operation | Measured Time |
|---|---:|
| Multi-model Phase 4 retraining (`train.py`, all 3 horizons × 8 models saved) | `214.99 s` (under concurrent pytest load) |
| Full Phase 5 evaluation (`1h`, `2h`, `3h` ensembles + regime + disagreement + drift + quality + ranking) | **`2.93 s`** |
| Publishing `150` rankings + `150` quality rows + ensembles + health + regime to Neon PostgreSQL | `~3m 20s` (row-by-row idempotent upsert over remote TLS) |
| Artifact sizes | `1h`: `3.87 MB`, `2h`: `3.62 MB`, `3h`: `~1–4 MB` |

Note: Compute is `< 3 seconds` for all 50 stocks × 3 horizons — well inside any 5-minute (300 s) cycle with zero GPU/Spark/Redis.
