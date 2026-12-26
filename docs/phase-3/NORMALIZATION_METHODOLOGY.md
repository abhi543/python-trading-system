# Normalization Methodology (`quant/features/normalization/__init__.py`)

All scalers are **strictly leakage-safe** (zero full-dataset fitting):
- **Volatility Normalization:** Returns (`ret_1/3/5/10/12/20`) divided by `atr_pct_14`; EMA distances divided by `atr_14` (`safe_div` prevents divide-by-zero).
- **Historical Rolling Scaling (`window=60`):** Trailing rolling z-score (`_rz_60`) and robust median/MAD z-score (`_rmad_60`, factor `1.4826`), clipped to `[-6, 6]`.
- **Cross-Sectional Scaling:** Same-timestamp median/MAD z-score (`_xs_rz`) across valid universe constituents.
