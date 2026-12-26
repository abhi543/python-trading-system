# Feature Leakage Audit (`quant/features/validation/__init__.py`)

Automated shock test (`detect_future_leakage`):
- Injects a **4×–5× price & volume shock strictly after `probe_index`** and verifies every feature at `0..probe_index` is bit-identical (`tol = 1e-9`).
- **Result (`test_leakage_detection_passes_all_symbol_features`):** **PASSED — 0 leaked features** across 100+ single-symbol features.
- Also enforces:
  1. Backward-looking rolling windows only.
  2. Completed-only `merge_asof` HTF joins.
  3. Same-timestamp cross-sectional grouping.
  4. Causal session VWAP & Volume Profile.
  5. Complete separation between `features` and `labels`.
