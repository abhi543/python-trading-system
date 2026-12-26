# Training Data Methodology — Phase 4

## Source Dataset

- **Dataset Version:** `nifty50_v1`
- **Features:** `data/datasets/nifty50_v1/features.parquet` (`18,750` rows × `299` columns)
- **Labels:** `data/datasets/nifty50_v1/labels.parquet` (`56,250` rows across `1h`, `2h`, `3h`)
- **Date Range:** `2026-12-18 03:45 UTC` → `2026-12-24 09:55 UTC` (**5 IST trading days**)
- **Universe:** All 50 NSE Nifty stocks + `^NSEI` market index context + completed-bar `1h` context
- **Source Integrity:** Real validated market data only (zero fabricated/synthetic market data used for training).

## Label Filtering

For each horizon (`1h`, `2h`, `3h`), [dataset.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/models/dataset.py) performs an exact inner join on `(symbol, timeframe, timestamp_utc)` keeping only rows where `label_status == 'VALID'`:

| Horizon | VALID Rows | INCOMPLETE_HORIZON Rows | Unique Valid Timestamps |
|---|---:|---:|---:|
| `1h` (12 bars) | 15,100 | 3,650 | 302 |
| `2h` (24 bars) | 12,100 | 6,650 | 242 |
| `3h` (36 bars) | 9,100 | 9,650 | 182 |

Rows near the end of an IST trading session that cannot complete the full forward horizon before 15:30 IST are explicitly excluded (`INCOMPLETE_HORIZON`), never filled with overnight moves.

## Feature Hygiene (Train-Split Only)

`select_feature_columns()` and `encode_design_matrix()` run **strictly on the training split** (`train_df`):

1. Excludes identifiers, raw OHLCV, metadata, and all label columns (`NON_FEATURE_COLS`).
2. Drops non-numeric columns (preserving `symbol` and `sector` as integer-coded categoricals).
3. Drops columns with `> 25%` null values in the training split (e.g., long lookback warm-up indicators on a 5-day window).
4. Drops constant columns (`nunique <= 1` on non-null finite values).
5. Replaces `±inf` with `NaN` and imputes missing values using **training-split medians only**.
6. Encodes `symbol` and `sector` using training-split vocabularies; unseen values map to `-1`.

## Known Sample Limitation

With only 5 trading days of Yahoo 5m history, this dataset validates **pipeline correctness, leakage prevention, calibration, and inference latency**. It is **insufficient** to prove statistical edge or live trading profitability across market regimes.
