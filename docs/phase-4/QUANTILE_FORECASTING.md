# Quantile Forecasting — Phase 4

## Target Distribution

For each stock and horizon (`1h`, `2h`, `3h`), models estimate three return quantiles:

- **Q10:** Lower return estimate (10th percentile)
- **Q50:** Median return estimate (50th percentile)
- **Q90:** Upper return estimate (90th percentile)

Corresponding future prices are derived from the latest validated reference price $P_0$:

$$P_{q} = P_0 \times (1 + r_{q})$$

> **Important:** `Q10`, `Q50`, and `Q90` are **statistical distribution estimates**, never guaranteed minimum, target, or maximum prices.

## Monotonicity Enforcement
Every quantile model (`ZeroReturnBaseline`, `RidgeReturnModel`, `LightGBMQuantileModel`) enforces non-crossing order:

`Q10 ≤ Q50 ≤ Q90`

via `q10 = np.minimum(q10, q50)` and `q90 = np.maximum(q90, q50)`.

## Evaluation Metrics
- **MAE / RMSE / Median Absolute Error** on `Q50`
- **Directional Accuracy** of `sign(Q50)` vs. actual return sign
- **Pinball Loss** at `α = 0.10`, `0.50`, `0.90`
- **Empirical Coverage (`Q10 ≤ y ≤ Q90`)** targeting ~`0.80` without artificially widening bands
- **Average Interval Width (`Q90 - Q10`)**
