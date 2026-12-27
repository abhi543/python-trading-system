# Concept Drift Detection — Phase 8

[drift_v2.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/adaptive/drift_v2.py) adds the one-sided **Page-Hinkley** sequential test alongside Phase 6's PSI + KS-test. Strictly separates **data drift** from **proven concept drift** (error deterioration on verified outcomes) and emits 3 alert levels: `INFORMATIONAL`, `WARNING`, `CRITICAL`. Never auto-retrains blindly.
