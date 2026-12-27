# Phase 16 Architecture
`quant/consensus/` unifies 6 normalized intelligence adapters into one explainable decision (`BUY_CANDIDATE`, `SELL_CANDIDATE`, `HOLD`, `NO_TRADE`) per `(symbol, horizon)`:
- `schema.py`, `adapters.py`, `correlation.py`, `engine.py`, `runner.py`.
- Serving: `app/services/phase16_consensus_service.py`, `app/data/phase16_snapshot_data.py` (**190 KB**), 8 `/api/consensus/*` endpoints, `/consensus` UI.
- Safety: `production_ready = False`, `auto_execute = False`, `risk_engine_override = False`.
