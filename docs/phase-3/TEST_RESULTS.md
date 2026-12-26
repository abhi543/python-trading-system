# Phase 3 Test Results

`venv\Scripts\python.exe -m pytest tests/ -v` → **`36 passed, 17 warnings in 18.42s`**:
- Phase 2 Days 1–7 (`29` tests): **all PASSED**
- Phase 3 (`tests/test_phase3_features.py`, `7` tests):
  - `test_registry_has_all_groups` — PASSED
  - `test_leakage_detection_passes_all_symbol_features` — PASSED (`0` leaked features across 100+ features)
  - `test_htf_asof_alignment_strictly_completed_only` — PASSED
  - `test_intraday_labels_respect_session_boundaries` — PASSED
  - `test_universe_pipeline_and_parquet_export` — PASSED
  - `test_alembic_0002_upgrade_and_downgrade` — PASSED
  - `test_feature_apis_auth_and_flask_regression` — PASSED
