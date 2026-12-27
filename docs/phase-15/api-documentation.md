# Phase 15 API Documentation
| Endpoint | Method | Purpose |
|---|---|---|
| `/api/regime/current` | GET | Latest Nifty 50 market regime + recent transitions. |
| `/api/regime/market-overview` | GET | Full 50-stock heatmap, distributions, observed 1h stats, optional `regime` & `volatility` filters. |
| `/api/regime/<symbol>` | GET | Stock regime, coexisting tags, MTF alignment, recent transitions, Phase 14 direction context. |
| `/api/regime/history/<symbol>` | GET | Last 12 chronological regime classifications for the symbol. |
| `/api/regime/strategy-compatibility` | GET | Existing-strategy compatibility matrix (`risk_engine_override=false`). |
| `/api/regime/model-health` | GET | Honest classifier status (`PRACTICE_ONLY`, `auto_retrain_enabled=false`). |
