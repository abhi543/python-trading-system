# Confidence Calibration — Phase 8

[calibration_v2.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/adaptive/calibration_v2.py) supports **Platt (sigmoid)** and **Isotonic** calibration fitted strictly on chronological calibration splits (never test data), with a minimum sample guard (`min_samples = 80`). Probabilities are never presented as guaranteed chances of profit.
