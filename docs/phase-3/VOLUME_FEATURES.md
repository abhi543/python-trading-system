# Volume Features (`quant/features/volume/__init__.py`)

- **Relative Volume:** `vol_sma_{5,10,20}`, `rvol_20`, trailing 20-bar percentile rank, `vol_accel_5`, median deviation.
- **IST Session VWAP:** Resets strictly at `Asia/Kolkata` session boundary; includes `vwap_dist`, `vwap_slope_3`, `vwap_chg_1`, `above_vwap`, `vwap_dist_atr`.
- **Money Flow:** `obv`, `obv_slope_5`, `ad_line`, `cmf_20`, `pv_corr_20`, `pv_divergence_proxy`.
- **Volume Profile (Approximation):** Causal within-session 24-bin `vp_poc`, `vp_vah`, `vp_val` (70% value area), normalized distances, and `vp_position`.
  > **Disclaimer:** Computed from OHLCV candle typical price × volume — **not** exchange tick-level volume-at-price or order-book flow.
