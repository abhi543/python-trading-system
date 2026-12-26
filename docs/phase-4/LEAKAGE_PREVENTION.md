# Leakage Prevention — Phase 4

## Protections Implemented

| # | Protection | Implementation |
|---|---|---|
| 1 | Completed candles only | Inherited from Phase 2 `CandleValidator` and Phase 3 `features.parquet` |
| 2 | Features separated from labels | `NON_FEATURE_COLS` strips every future/label column before design matrix creation |
| 3 | No random train/test splits | `purged_chronological_splits()` partitions strictly by sorted `timestamp_utc` |
| 4 | Synchronized splits across all 50 stocks | Every stock shares identical timestamp boundaries so stock A's future cannot leak into stock B's train set |
| 5 | Horizon purge gaps | Strict gap of `purge_bars` (`12` for `1h`, `24` for `2h`, `36` for `3h`) separates train→val and val→test |
| 6 | Train-only feature selection & imputation | Null filtering, constant detection, medians, `StandardScaler`, and category maps fitted strictly on `train_df` |
| 7 | Validation-only probability calibration | `TemperatureCalibrator` is fitted on held-out `val_df` predictions, never `train_df` or `test_df` |
| 8 | Duplicate prevention | `drop_duplicates(subset=['symbol', 'timeframe', 'timestamp_utc'])` before splitting |
| 9 | Unseen final test set | Model selection compares `val_metrics['log_loss']` (direction) and `val_metrics['mae']` (quantile); `test_df` is never touched during selection |
| 10 | Higher-timeframe as-of safety | Verified in Phase 3 leakage audit (`1h` context joined strictly on completed bar close ≤ `5m` bar timestamp) |

## Automated Verification

`tests/test_phase4_models.py` includes synthetic unit tests confirming:
- `purged_chronological_splits()` enforces `max(train_ts) < min(val_ts)` and `max(val_ts) < min(test_ts)` with at least `purge_bars` intervening timestamps.
- Feature selection and label stripping reject all label columns (`future_return`, `direction_class`, etc.).
- Calibration probabilities stay valid (`[0, 1]`, sum to `1.0`).
