# Feature Registry (`quant/features/registry.py`)

Every registered feature stores: `name`, `group`, `description`, `formula`, `source_columns`, `timeframe`, `lookback`, `version`, `status`, and `availability_rule` (`bar_close_utc <= feature_ts_utc`).

Groups registered in `build_default_registry()`:
- `price`: returns (`1,2,3,5,10,12,20,40`), SMAs (`5,10,20,50,100,200`), EMAs (`5,9,10,20,30,50,100,200`), session/previous-day distances, candle anatomy, OLS slope/R².
- `technical`: RSI (`7,14,21`), ATR (`7,14,21`), MACD (`12/26/9`), Stochastic (`14/3`), ADX/`+DI`/`-DI` (`14`), Bollinger (`20,2`), CCI (`20`), Williams %R (`14`), ROC (`10`), MFI (`14`).
- `volume`: `rvol_20`, IST `session_vwap`, `vwap_dist`, `obv`, `cmf_20`, approx `vp_poc` / `vp_vah` / `vp_val`.
- `statistical`: rolling std & Parkinson/Garman-Klass/Rogers-Satchell vol (`5,10,20,40,60`), skewness, kurtosis, autocorrelation, trailing `vol_regime`.
- `market` & `cross_sectional`: `nifty_ret_1`, `nifty_beta_20`, `nifty_corr_20`, `ad_ratio`, `pct_above_ema20`, `xs_ret_rank`, `xs_rvol_rank`.
- `temporal` & `normalization`: `session_minute`, `session_progress`, `ret_1_atr_norm`.

Query live via `GET /api/features/registry` (Worker API key or Admin auth required).
