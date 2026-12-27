# Dependency Map — Phase 13

```text
Vercel Flask UI (/, /bot, /ai-lab, /market, /risk, /execution, /strategy, /signals, /adaptive, /data-health)
    └── app/routes/api.py
            ├── app/services/platform_config.py   (SINGLE SOURCE OF TRUTH)
            ├── app/services/trading_state.py     (8-state model + honest health matrix)
            ├── app/services/permission_gate.py   (AI -> Strategy -> Risk -> Execution -> Human)
            ├── app/services/alpha_brain_bridge.py
            ├── app/services/paper_trader.py
            └── Neon PostgreSQL (SQLAlchemy + Alembic 0005)
```

Local worker (`start_market_worker.bat`): `quant/{features,models,intelligence,accountability,adaptive,multifactor,risk,execution,strategy}/` → writes validated snapshots to Neon PostgreSQL.
