# Paper Performance Methodology — Phase 6

[paper_tracker.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/accountability/paper_tracker.py) tracks strictly **hypothetical** virtual trades (`hypothetical = True`) separately from forecast accuracy, applying realistic NSE equity intraday costs & slippage (`IntradayCostConfig`, ~`0.1467%` round-trip). Zero live broker orders exist.
