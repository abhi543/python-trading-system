# Statistical & Volatility Regime Features (`quant/features/statistical/__init__.py`)

- **Windows (`5, 10, 20, 40, 60`):** `ret_std`, `ret_var`, `ret_mean_abs`, `ret_med_abs`, `hl_range_mean`, **Parkinson**, **Garman-Klass**, and **Rogers-Satchell** volatility estimators.
- **Distribution (20-bar):** skewness, kurtosis, Q90−Q10 range, max gain, max loss, rolling max drawdown.
- **Persistence:** lag-1 and lag-2 return autocorrelation (`20`-bar rolling).
- **Volatility Regime:** Trailing `vol_pct_rank` over `120` bars → `0=Low (<=25%)`, `1=Normal`, `2=High (>=75%)`, `3=Extreme (>=95%)`. Strictly backward-looking.
