# Model Drift Monitoring — Phase 5

[drift_monitor.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/intelligence/drift_monitor.py) monitors:
- **Feature drift** via Population Stability Index (`compute_psi`, `warn ≥ 0.15`, `degraded ≥ 0.35`).
- **Performance degradation** via log-loss increase (`+5%` warn, `+15%` degraded).
- **Interval coverage drift** (`Q10–Q90` outside `60%–96%`).

Statuses: `HEALTHY`, `WARNING`, `DEGRADED`, `SUSPENDED`, `INSUFFICIENT_DATA`. Models are **never** suspended or retrained automatically on small sample counts (`min_samples = 100`).
