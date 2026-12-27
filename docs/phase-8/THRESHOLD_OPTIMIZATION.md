# Threshold Optimization — Phase 8

[threshold_optimizer.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/adaptive/threshold_optimizer.py) evaluates `50%, 55%, 60%, 65%, 70%, 75%, 80%, 85%` strictly on chronological validation history net of NSE intraday costs (`0.1467%` round-trip). Safely retains the default **`55%`** threshold when sample size is insufficient (`min_total_rows = 300`, `min_signals = 30`).
