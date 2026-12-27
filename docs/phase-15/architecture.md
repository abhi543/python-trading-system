# Phase 15 Architecture
Extends Phase 5/8 regime detectors without rewriting them via `quant/regime/`:
- `classifier.py`: explainable coexisting regime classifier + multi-timeframe (`5m`, `15m`, `30m`, `1h`, `daily_proxy`).
- `transitions.py`: hysteresis-guarded transition detector (`min_persistence_bars=2`).
- `strategy_compat.py`: compatibility matrix for **existing strategies only** (no new strategies, no risk override).
- `engine.py`: chronological runner producing `data/models/phase15_regime_summary.json`, `app/data/phase15_snapshot.json`, and `app/data/phase15_snapshot_data.py`.
- Serving: `app/services/phase15_regime_service.py`, 6 `/api/regime/*` endpoints, `/regime` dashboard.
