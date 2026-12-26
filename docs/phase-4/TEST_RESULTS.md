# Test Results — Phase 4

## Verification Matrix

| Check | Result | Notes |
|---|---|---|
| Full pytest suite (`tests/`) | **42 passed in 18.89s** | Covers Phase 2, Phase 3, Phase 4 + Flask `/`, `/bot`, `/health` regressions |
| `purged_chronological_splits()` fix for `3h` | **PASS** | `3h` (`182` unique timestamps) now produces valid purged split (`3,000 / 1,200 / 1,300` rows) |
| Full real-data training run (`nifty50_v1`) | **PASS** | All 3 horizons completed in `67.63s` with zero errors or warnings |
| Inference benchmark (`1 / 10 / 50` stocks) | **PASS** | `20.9 ms` load, `216.7 ms` for 150 Nifty 50 predictions |
| Alembic `0003_phase4_models` on Neon PostgreSQL | **PASS** | Upgraded cleanly `0002_phase3_features -> 0003_phase4_models (head)` |
| Dataset fragmentation & sklearn deprecation warnings | **FIXED** | `pd.concat` in `dataset.py`, `alpha=1.0/c_reg` in `linear.py` |
