# Phase 15 Feature Engineering
Reuses Phase 3 features (`data/datasets/nifty50_v1/features.parquet`) — zero duplicated indicators:
`close`, `ema_9`, `ema_20`, `ema_50`, `ret_1`, `ret_5`, `ret_10`, `ret_12`, `ret_20`, `rsi_14`, `atr_pct_14`, `vol_std_5`, `vol_std_20`, `rvol_20`, `breadth_pct_positive`.
All inputs are strictly backward-looking.
