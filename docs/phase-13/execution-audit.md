# Execution Audit — Phase 13

- Broker: **Zerodha Kite Connect is NOT connected** (`live_broker_orders = DISABLED`). All executions are strictly **paper trading** or **simulated** (`quant/execution/`).
- Phase 13 formalizes the 13-state order lifecycle (`CREATED`, `VALIDATING`, `REJECTED`, `APPROVED`, `SUBMITTED`, `OPEN`, `PARTIALLY_FILLED`, `FILLED`, `CANCEL_PENDING`, `CANCELLED`, `REJECTED_BY_BROKER`, `EXPIRED`, `ERROR`) and idempotency-key duplicate protection in `app/services/permission_gate.py`.
- Never blindly retries an uncertain order submission without checking reconciliation state first.
