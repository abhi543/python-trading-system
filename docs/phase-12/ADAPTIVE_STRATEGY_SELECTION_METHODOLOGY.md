# Adaptive Strategy Selection Methodology — Phase 12

[adaptive_selector.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/strategy/adaptive_selector.py) returns `STRATEGY_ACTIVE`, `STRATEGY_NOT_SUITABLE`, `REDUCE_PRIORITY`, `WAIT_FOR_CONFIRMATION`, or `NO_STRATEGY_RECOMMENDED`. On uncertain/transition regimes or insufficient trades (`< 30`), it honestly outputs `NO_STRATEGY_RECOMMENDED`.
