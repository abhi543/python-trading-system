# Phase 15 Forecast–Regime Analysis
Phase 15 attaches the current stock regime context (`regime_label`, `volatility_state`, `mtf_alignment`) alongside Phase 14's `30M`/`1H`/`2H`/`3H` directions **read-only**.
- Phase 14 probabilities are **never altered or inflated** by regime labels.
- Until `>= 30` trading days of live logged outcomes accumulate in `prediction_outcomes`, per-regime model accuracy remains in `PRACTICE_ONLY`.
