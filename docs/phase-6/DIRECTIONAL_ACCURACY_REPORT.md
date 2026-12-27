# Directional Accuracy Report — Phase 6

[evaluator.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/accountability/evaluator.py) computes overall accuracy plus per-class precision, recall, F1, and support for `UP`, `NEUTRAL`, and `DOWN` — alongside explicit `sample_count` and `INSUFFICIENT_DATA` guards (`min_samples = 30`). Live outcome matching currently has `0` completed rows; metrics will populate automatically as new sessions close after predictions are logged.
