# Walk-Forward Validation — Phase 4

## Methodology

[validation.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/models/validation.py) implements `purged_chronological_splits(df, n_splits, purge_bars, train_frac, val_frac)`.

### Rules
1. Extract sorted unique `timestamp_utc` values across the full 50-stock panel.
2. Construct contiguous chronological windows: `[TRAIN] —(purge gap)→ [VAL] —(purge gap)→ [TEST]`.
3. Every stock observed at a given timestamp is assigned to the same split (panel synchronization).
4. Between `TRAIN` and `VAL`, and between `VAL` and `TEST`, `purge_bars` timestamps are dropped (`12` for `1h`, `24` for `2h`, `36` for `3h`).

### Bug Caught & Fixed During Phase 4 Run
On the initial 5-day run for horizon `3h` (`182` unique timestamps), the rolling multi-split loop entered with `n_ts >= purge_bars * 2 + 40` (`182 >= 112`) but broke out with 0 splits because `te_end > 182`. `purged_chronological_splits()` was patched to cleanly fall back to a **single strictly purged chronological split** preserving the full `purge_bars` gap whenever the rolling loop yields 0 splits (`rem = n_ts - 2 * purge_bars`).

## Multi-Window Expansion Plan
As the local worker (`start_market_worker.bat`) accumulates 30–90+ trading days of 5m candles, `n_splits=3+` rolling walk-forward folds will automatically activate without code changes, enabling regime-by-regime evaluation across trending, sideways, volatile, bullish, and bearish sessions.
