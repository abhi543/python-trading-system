# Model Performance Monitoring — Phase 6

Persistent snapshots live in `model_performance_snapshots` (`GLOBAL`, `REGIME`, `SECTOR`, `STOCK` scopes). Every snapshot stores `sample_count` and explicit status (`SUFFICIENT` vs `INSUFFICIENT_DATA`). `/api/monitoring/model-health` and `/ai-lab` expose live health honestly.
