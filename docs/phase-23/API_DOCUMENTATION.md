# Phase 23 API Documentation
| Endpoint | Method | Purpose |
|---|---|---|
| `/api/microstructure/v2/capabilities` | GET | Honest L1/L2/tick/OHLCV provider capability matrix. |
| `/api/microstructure/v2/overview` | GET | 50-stock liquidity, VWAP, POC/VAH/VAL & CLV proxy table. |
| `/api/microstructure/v2/<symbol>` | GET | Single-stock microstructure payload. |
| `/api/microstructure/v2/health` | GET | Capability & safety flags (`risk_engine_override=false`). |
