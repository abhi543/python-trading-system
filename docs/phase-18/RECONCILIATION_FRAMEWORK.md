# Reconciliation Framework (Phase 18)
Implemented in `quant/oms/reconciliation.py`:
- Detects `MISSING_IN_BROKER`, `QTY_MISMATCH`, `CANCELLED_ACTIVE_MISMATCH`, `UNKNOWN_BROKER_ORDER`.
- When Zerodha is disconnected, returns `BROKER_UNAVAILABLE` honestly.
- **Never** submits automatic corrective orders or silently mutates historical records.
