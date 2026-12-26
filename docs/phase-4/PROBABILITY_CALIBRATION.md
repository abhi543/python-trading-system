# Probability Calibration — Phase 4

## Method

[calibration.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/models/calibration.py) implements **Temperature Scaling** (`TemperatureCalibrator`) for multiclass direction probabilities `[DOWN, NEUTRAL, UP]`:

$$\tilde{p}_c = \frac{\exp(\log p_c / T)}{\sum_k \exp(\log p_k / T)}$$

- Single scalar parameter $T \in [0.25, 5.0]$ found via bounded minimization (`scipy.optimize.minimize_scalar`) of multiclass log loss.
- **Fitted strictly on held-out validation predictions**, never on training data or test data.
- Ensures calibrated probabilities remain strictly in `[0, 1]` and sum to `1.0` per row.
- Saved directly inside each versioned `bundle_{horizon}_{dataset_version}.joblib` artifact.

## Evaluation Metrics
- **Multiclass Log Loss** (before vs. after calibration on validation set, and out-of-sample on test set)
- **Multiclass Brier Score** (lower is better; random uniform 3-class ≈ `0.667`)
- **Expected Calibration Error (ECE)** across 10 confidence bins

## Policy
Uncalibrated raw model probabilities are **never** presented as trustworthy confidence scores, and a model with poor test-set ECE/log-loss is never promoted to `PRODUCTION`.
