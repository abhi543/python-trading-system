# Ensemble Methodology — Phase 5

## Supported Methods
1. **`simple_average`:** Equal-weight blend of eligible models (excludes `baseline_majority`).
2. **`val_logloss_weighted`:** Softmax over negative **held-out validation** log-loss with uniform smoothing (`weight_smoothing = 0.15`) to prevent overfitting.

## Safeguards
- Weights are calculated **strictly from validation data** — never from the final test set or future outcomes.
- Direction probabilities are clipped to `[0, 1]` and renormalized to sum to `1.0`.
- Return quantiles combine weighted `Q50` and outer bounds widened by inter-model `Q50` dispersion (`± 0.5 × std`), enforcing `Q10 ≤ Q50 ≤ Q90`.
- Model disagreement (`disagreement.py`) explicitly measures probability dispersion, return dispersion, and hard UP-vs-DOWN conflicts.
