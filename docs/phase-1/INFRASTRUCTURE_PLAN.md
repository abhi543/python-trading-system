# Infrastructure & Deployment Plan — Phased Blueprint

> **Phase 1 Status:** Architecture plan only. No infrastructure was purchased or provisioned.

## 1. Preserving the Existing Vercel Frontend

The existing Vercel deployment (`https://python-trading-system.vercel.app/`) stays live as the **web UI tier**. When the persistent FastAPI backend is introduced in Phases 2–3, the frontend switches API calls via a single environment-configured base URL (`API_BASE_URL`), with zero downtime to existing paper-trading views.

## 2. What Is Required Now vs. What Can Be Postponed

| Component | Priority | Recommendation |
|---|---|---|
| **PostgreSQL (Neon)** | **REQUIRED (Phase 2)** | Eliminates Vercel's ephemeral `/tmp/trading.db` data loss immediately. Free tier handles Nifty 50 scale-to-zero nicely. |
| **Persistent Python Backend (FastAPI)** | **REQUIRED (Phase 2–3)** | Needed for reliable 5-minute 50-stock ingestion and global ML inference without serverless timeouts. Host on a single small container (e.g., Railway, Render, Fly.io, or a single VPS with Docker). |
| **Background Worker (Scheduler)** | **REQUIRED (Phase 2–3)** | Single APScheduler/worker process inside the same Docker stack (`ingest` → `validate` → `features` → `predict` → `verify`). No Kubernetes needed. |
| **Parquet + Object Storage (R2/S3)** | **Phase 2–3 (Low Cost)** | Store immutable historical OHLCV & ML training snapshots; Cloudflare R2 / S3 free tier is plenty. |
| **TimescaleDB extension** | **Phase 3 (Optional Upgrade)** | Use plain Postgres first; enable TimescaleDB hypertables once `historical_candles` exceeds ~5–10M rows. |
| **Redis** | **Postpone (Phase 4+)** | Only needed when multiple API replicas or high concurrent dashboard traffic demand sub-10ms shared caching. |
| **MLflow** | **Postpone (Phase 3–4)** | Until Phase 3, track model runs in Postgres `model_versions` + Parquet/local artifact URIs. Add MLflow when running frequent hyperparameter sweeps. |
| **Prometheus + Grafana** | **Postpone (Phase 4+)** | Start with structured JSON logs + `system_health` DB table + lightweight uptime checks. Add Prometheus/Grafana once multi-service SLAs matter. |

## 3. Recommended Deployment Diagram

```mermaid
flowchart LR
    U["User Browser"] --> V["Vercel (Existing UI / Frontend)"]
    V -->|"HTTPS REST (Auth)"| API["FastAPI Backend (Docker Container)"]
    API --> PG[("PostgreSQL (Neon / TimescaleDB)")]
    API --> R2[("Parquet / Object Storage")]
    W["Persistent Python Worker (APScheduler)"] -->|"5-min ingest & predict"| PG
    W -->|"Snapshot export"| R2
    W -->|"Fetch OHLCV"| MD["Market Data Provider API"]
    W -->|"Alerts / Health"| PG
    API -.->|"Optional Phase 4+"| REDIS[("Redis Cache")]
```

## 4. Avoiding Over-Engineering

- Keep **Backend API + Worker** in a **single repository/image** with two container commands (`uvicorn ...` and `python -m worker`) via `docker-compose.yml` during Phases 2–3.
- Do **not** split into microservices until throughput or team size genuinely requires it.
