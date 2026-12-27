# Phase 15 Classification Methodology
Transparent rule-based baseline (`classifier_version: phase15-regime-v1`):
- Weighted points across price vs `EMA20`, `EMA9/20/50` alignment, `ret_5`, `ret_20`, and market breadth (for `NIFTY_50` scope).
- Conflicting signals (e.g., short-term return opposing 20-bar trend, RSI opposing trend) reduce confidence explicitly and are returned in `conflicting_evidence`.
- ML regime models (HMM/GMM) are deferred until `>= 30` trading days of data exist to validate improvements over this rule-based baseline.
