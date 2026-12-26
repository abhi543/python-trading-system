# Technical Indicator Features (`quant/features/technical/__init__.py`)

Indicators are **features only** (no BUY/SELL decisions in Phase 3):
- **RSI (`7, 14, 21`):** Wilder smoothing, value, 1-bar change, 3-bar slope, distance from 50, OB/OS state (`>=70` / `<=30`).
- **MACD (`12/26/9`):** line, signal, histogram, hist change/slope, zero-line & cross states.
- **Stochastic (`14/3`):** `%K`, `%D`, cross state, distance from 50.
- **ATR (`7, 14, 21`):** Wilder ATR, `atr_pct`, `atr_norm_ret_1`, `atr_vol_expansion` (`ATR_7/ATR_21`).
- **ADX (`14`):** `adx_14`, `+DI`, `-DI`, spread, 1-bar change.
- **Bollinger Bands (`20, 2`):** upper/mid/lower, bandwidth, `%B`, distances, 3-bar bandwidth change.
- **Additional:** `cci_20`, `williams_r_14`, `roc_10`, `mfi_14`. *(Parabolic SAR deferred pending numerical validation.)*
