# Prediction Quality Methodology — Phase 5

[quality_scorer.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/intelligence/quality_scorer.py) produces an interpretable **0–100 reliability evidence score** — explicitly **NOT a probability of profit**:

| Component | Max Points |
|---|---:|
| Directional conviction | 25 |
| Model agreement | 20 |
| Forecast interval tightness | 15 |
| Net return after NSE costs | 15 |
| Historical data depth (days) | 15 |
| Data quality & model health | 10 |

Display bands: `80–100` (`STRONG_EVIDENCE`), `60–79` (`MODERATE_EVIDENCE`), `40–59` (`WEAK_EVIDENCE`), `0–39` (`LOW_RELIABILITY`). Every score stores positive and negative reason factors.
