# Market Context Features (`quant/features/market/__init__.py`)

- **Index Alignment (`compute_index_context`):** Strict `timestamp_utc` join with `^NSEI` (Nifty 50): `nifty_ret_1`, `nifty_ret_6`, `nifty_vol_20`, rolling 20-bar **`nifty_corr_20`**, **`nifty_beta_20`**, and **`nifty_rel_str_6`**.
- **Market Breadth (`compute_cross_sectional_and_breadth`):** Same-timestamp `breadth_advancing`, `breadth_declining`, `ad_ratio`, `breadth_pct_pos`, `pct_above_ema9/20/50`. Excludes missing stocks (never zero-fills).
- **Sector Strength:** `sector_ret_1_mean` and `stock_minus_sector_ret_1`.
