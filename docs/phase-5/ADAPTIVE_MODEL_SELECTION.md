# Adaptive Model Selection — Phase 5

[model_selector.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/intelligence/model_selector.py) selects a regime-specialized model **only** when:
- Detected regime is not `TRANSITION`, AND
- Validated sample count in that regime meets `min_regime_samples` (`200`).

Otherwise it explicitly logs `fallback_used = True` and falls back safely to the global validated model or weighted ensemble. On the current 5-day dataset, all horizons correctly use `GLOBAL_FALLBACK`.
