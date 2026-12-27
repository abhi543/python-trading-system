# Adaptive Stock Selection — Phase 8

[stock_ranker.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/adaptive/stock_ranker.py) applies **Empirical-Bayes shrinkage** (`(n * acc + m * prior) / (n + m)`) with error penalty so small-sample lucky stocks cannot artificially rank #1. Advisory only — stocks are never deleted or auto-excluded.
