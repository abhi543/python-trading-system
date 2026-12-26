# Ingestion Worker Architecture (Phase 2 — Days 5–6)

## Single Controlled Scheduler (`app/worker/scheduler.py`)
- Runs as a dedicated persistent Railway service (`Service B`), completely independent of Vercel serverless.
- **Replicas:** Exactly **1** active replica (`max_instances=1`, `coalesce=True`).
- **Timezone:** Uses `Asia/Kolkata` for NSE session scheduling (`09:15–15:30 IST`, Mon–Fri) and UTC (`TIMESTAMPTZ`) for all database timestamps.

## Registered Jobs
| Job ID | Schedule (`Asia/Kolkata`) | Purpose |
|---|---|---|
| `nse_5m_ingest` | `mon-fri`, `09:00–15:55`, every `5m` | Checks `NSECalendar.is_within_session()`, fetches `5m` bars, validates, upserts, updates `system_health` |
| `nse_eod_reconcile` | `mon-fri`, `15:40 IST` | Post-close final `15m`, `1h`, and `1d` reconciliation |

## Reliability & Observability
- Graceful `SIGINT` / `SIGTERM` shutdown.
- Structured JSON logs (`job_started`, `job_completed`, `records_received`, `records_upserted`, `validation_failures`, `duration_ms`).
- Writes live status (`OK` / `DEGRADED` / `DOWN`), `last_success_at`, `last_failure_at`, and `error_message` to `system_health`.
- Repeated runs are fully idempotent via unique constraints + `ON CONFLICT DO UPDATE`.
