# Model Drift Methodology — Phase 6

[drift_engine.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/accountability/drift_engine.py) monitors:
- **Feature drift:** Population Stability Index (`warn ≥ 0.15`, `degraded ≥ 0.35`) + two-sample Kolmogorov–Smirnov test (`p < 0.01`).
- **Concept drift:** Rolling log-loss (`+5%` warn, `+15%` degraded) and accuracy drop (`-10 pp`).
- **Safety guard:** Below `min_samples = 100`, returns `INSUFFICIENT_DATA` and never suspends a model on isolated losses.
