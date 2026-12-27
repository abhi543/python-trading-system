# Prediction Outcome Methodology — Phase 6

[outcome_matcher.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/accountability/outcome_matcher.py) pairs pending `model_predictions` with completed same-session 5-minute candles:
- `1h` = 12 bars (60 min), `2h` = 24 bars (120 min), `3h` = 36 bars (180 min).
- Strict same-session IST boundary check (`09:15–15:30 IST`) — never bridges overnight moves.
- Explicit statuses: `PENDING`, `COMPLETED`, `INVALID_DATA`, `MISSING_OUTCOME`.
- Records `actual_return`, `actual_direction`, `direction_correct`, `in_q10_q90_band`, `abs_error`, plus `MFE` and `MAE`.
- Missing outcomes are **never** marked as prediction failures.
