# Phase 17 Audit
- **Reused:** `app/services/platform_config.py` (single source of truth), `app/services/permission_gate.py`, `quant/models/config.py::IntradayCostConfig`, and existing `quant/risk/` (left untouched).
- **Added (`quant/risk_intelligence/`):** portfolio-level exposure, conservative dynamic risk adjustments (`<= 1.0`), tick/direction-validated position sizing, 8 synthetic stress scenarios, and thread-safe atomic pre-trade reservation gate (`SHADOW` mode).
- **Dependencies:** Zerodha Kite Connect is `NOT_CONNECTED`; live broker reconciliation is explicitly flagged rather than fabricated.
