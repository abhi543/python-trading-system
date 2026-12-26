# Model Evaluation — Phase 4

Full quantitative evaluation output is archived in `data/models/evaluation_nifty50_v1.json`.

## Summary of Findings (`nifty50_v1`, 5 IST Trading Days)

1. **Direction log-loss vs. random (1.0986):**
   - `1h` test log-loss ranges `1.0898` (`logistic_regression`) to `1.1141` (`lightgbm_direction`), essentially near uniform random chance (`ln(3) ≈ 1.0986`).
   - `2h` test log-loss is best for `baseline_class_freq` (`1.0849`); all learned models degrade on the shifted final test session.
   - `3h` test log-loss shows severe overfitting by `logistic_regression` (`1.3498`) and `lightgbm_direction` (`1.2404`) when trained on only ~3,000 rows from ~2 days.
2. **Quantile interval coverage (target ≈ `0.80`):**
   - `baseline_zero_return` achieved near-target coverage across all horizons (`0.787`, `0.842`, `0.735`) and **won MAE on every horizon**.
   - Learned quantile models (`ridge_regression`, `lightgbm_quantile`) under-covered on test (`0.305`–`0.731`) because intra-week volatility regime shifted between train and test.
3. **Transaction-cost reality:**
   - The `NoTradeEngine` kept almost all forecasts in `NO_TRADE` on `1h` and `2h` (`0–1` eligible signals), preventing churn losses.
   - On `3h`, where `logistic_regression` and `lightgbm_direction` generated 237 and 19 signals respectively, net expectancy after NSE intraday costs was **negative** (`-0.510%` and `-0.415%`).

## Conclusion

These metrics are **real, uninflated, out-of-sample measurements**. They confirm that the evaluation harness catches overfitting immediately and that **no model should be promoted to `PRODUCTION`** until 30–90+ trading days of data are collected.
