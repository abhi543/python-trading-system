# Prediction Quality Gate — Phase 8

[quality_gate.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/adaptive/quality_gate.py) outputs 5 states: `HIGH_QUALITY`, `MODERATE_QUALITY`, `LOW_QUALITY`, `NO_TRADE`, `INSUFFICIENT_DATA`. High model confidence alone **never** produces `HIGH_QUALITY` — it also requires sufficient history (`>= 20` days), valid data, healthy model, positive net return after NSE costs, agreement, and quality score.
