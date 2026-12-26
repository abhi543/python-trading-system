# Cross-Sectional Features (`quant/features/market/__init__.py`)

Computed strictly across available Nifty 50 constituents at the **same `timestamp_utc`**:
- `xs_valid_count` (explicit constituent coverage count).
- Percentile ranks: `xs_ret_1_rank`, `xs_mom_5_rank`, `xs_rsi_14_rank`, `xs_rvol_20_rank`, `xs_vol_20_rank`, `xs_vwap_dist_rank`.
- Dispersion & deviation: `xs_median_ret_1`, `xs_disp_ret_1`, `xs_dev_ret_1`.
- Cross-sectional robust z-scores (`_xs_rz`) via median/MAD.
- Missing stocks are excluded rather than filled with `0`.
