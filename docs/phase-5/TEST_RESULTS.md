# Test Results — Phase 5

| Check | Result | Notes |
|---|---|---|
| Full pytest suite (`tests/`) | **51 passed, 22 warnings in 65.53s** | All Phase 2, 3, 4, 5 & Flask regression tests green |
| New Phase 5 tests (`tests/test_phase5_intelligence.py`) | **9/9 passed** | Ensemble, disagreement, regime, adaptive selector, quality, NO-TRADE, ranker, drift/PSI, Alembic `0004`, API auth & Flask regressions |
| Alembic `0004_phase5_intelligence` on Neon PostgreSQL | **PASS** | `0003_phase4_models → 0004_phase5_intelligence (head)` |
| Idempotent guard fix in `0004_phase5_intelligence.py` | **FIXED** | Safely skips tables already created in local SQLite during Flask smoke tests |
| Phase 5 comparative backtest & Neon publish | **PASS** | `2.93 s` compute, `150` rankings + regime `TRANSITION` published live |
