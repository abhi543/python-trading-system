# Adaptive Intelligence Architecture — Phase 8

Extends Phases 4–7 additively inside `quant/adaptive/` without replacing working code:
- `regime_v2.py` — 10-state market regime + `UNCERTAIN`
- `drift_v2.py` — Page-Hinkley sequential concept drift + 3-tier alerts
- `calibration_v2.py` — Chronological Platt (sigmoid) & Isotonic calibration
- `stock_ranker.py` — Empirical-Bayes shrinkage adaptive stock ranking
- `threshold_optimizer.py` — Nested chronological threshold optimization (`50%..85%`)
- `quality_gate.py` — 5-state Prediction Quality Gate (`HIGH_QUALITY` .. `INSUFFICIENT_DATA`)
- `/adaptive` (`adaptive.html`) + `/api/platform/adaptive` (lightweight Neon read)
