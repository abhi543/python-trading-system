# Phase 2 FastAPI Data Service — API Documentation

Base URL: Railway Service A (`uvicorn app.fastapi_app:app`).

| Endpoint | Method | Auth | Description |
|---|---|---|---|
| `/health` | `GET` | Public | Lightweight container liveness check |
| `/api/data-health` | `GET` | Public | DB connectivity, active provider, active symbol count, candle counts, latest UTC timestamp, missing/duplicate/invalid counts, worker & backfill status, latest validation summary |
| `/api/provider-health` | `GET` | Public | Active provider availability, market status (`Asia/Kolkata`), and request stats |
| `/api/worker-status` | `GET` | Worker API Key / Admin | Detailed `system_health` status across all components |
| `/api/admin/ingest-now` | `POST` | Worker API Key / Admin | Manually trigger a validated ingestion cycle (`IngestRequest`) |
| `/api/admin/backfill` | `POST` | Worker API Key / Admin | Trigger a resumable historical backfill (`BackfillRequest`) |

**Auth Headers:** `X-API-Key`, `X-Admin-Password`, or `Authorization: Bearer <token>`.
