# Prediction Intelligence Architecture — Phase 5

Phase 5 sits directly above Phase 4 models as an honest, modular intelligence layer:

```text
Phase 4 Multi-Model Bundles (Logistic, LightGBM, Random Forest, Ridge, Baselines)
   │
   ├── ensemble.py           # Simple & validation-weighted combination + monotonic quantiles
   ├── disagreement.py       # Direction agreement, prob/return dispersion, hard conflict flags
   ├── regime_detector.py    # Zero-lookahead rules (BULLISH/BEARISH/SIDEWAYS/HIGH_VOL/LOW_VOL/TRANSITION)
   ├── model_selector.py     # Regime-aware selection with min-sample safeguard & global fallback
   ├── quality_scorer.py     # 0–100 reliability evidence score (NOT probability of profit)
   ├── opportunity_ranker.py # Cost-aware Nifty 50 ranking (gross vs net NSE intraday costs)
   ├── no_trade.py           # 9 canonical NO-TRADE reason codes + separated research flags
   ├── drift_monitor.py      # PSI feature drift + rolling degradation -> HEALTHY/WARNING/DEGRADED/INSUFFICIENT_DATA
   ├── accountability.py     # Immutable prediction_outcomes matcher (never overwrites forecasts)
   └── pipeline.py           # End-to-end comparative backtest & Neon PostgreSQL publisher
```

- Heavy computation runs **locally/offline**; Vercel Flask serves `/ai-lab` and `/api/ai-lab/intelligence` directly from Neon PostgreSQL with zero heavy ML dependencies.
- All outputs remain strictly **`VALIDATION` / `PRACTICE_ONLY`** — zero live broker execution.
