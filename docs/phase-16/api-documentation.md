# Phase 16 API Documentation
| Endpoint | Method | Purpose |
|---|---|---|
| `/api/consensus/market` | GET | Decision distribution, breadth, group caps, pairwise correlation matrix. |
| `/api/consensus/universe` | GET | Filterable 50-stock table (`horizon`, `decision`, `min_quality`, `limit`, `offset`). |
| `/api/consensus/<symbol>` | GET | All 4 horizons (`30M`, `1H`, `2H`, `3H`) for one stock. |
| `/api/consensus/<symbol>/<horizon>` | GET | Single stock + single horizon consensus decision. |
| `/api/consensus/history/<symbol>` | GET | Evaluated decision snapshots (no fabricated history). |
| `/api/consensus/performance` | GET | Decision distribution, reliability priors & correlation diagnostics. |
| `/api/consensus/source-reliability` | GET | Per-source reliability scores & 1H correlation matrix. |
| `/api/consensus/model-health` | GET | Honest `PRACTICE_ONLY` status (`auto_execute=false`, `risk_engine_override=false`). |
