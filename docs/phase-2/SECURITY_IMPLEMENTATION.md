# Security Implementation (Phase 2)

Implemented in [app/security.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/app/security.py), [app/fastapi_app.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/app/fastapi_app.py), and [run.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/run.py).

## Controls Implemented
- **Hashed Admin & Worker Auth:** PBKDF2-HMAC-SHA256 (`200,000` iterations) with `hmac.compare_digest` constant-time verification. Plaintext passwords are never stored.
- **API Key Rotation:** `WORKER_API_KEY_HASHES` accepts comma-separated hashes for zero-downtime key rotation.
- **Fail-Closed Protected Endpoints:** `/api/worker-status`, `/api/admin/ingest-now`, and `/api/admin/backfill` return `401 Unauthorized` when missing or invalid credentials.
- **Request Validation:** Pydantic v2 schemas (`IngestRequest`, `BackfillRequest`) cap symbol list and timeframe counts.
- **Rate Limiting:** Sliding-window per-IP middleware (`API_RATE_LIMIT_PER_MIN`, default `120`/min).
- **CORS Allowlist:** Configured via `ALLOWED_ORIGINS` (defaults to the Vercel production origins + localhost).
- **Sanitized Errors & Debug Gate:** FastAPI and Flask (`run.py`) hide stack traces in production environments (`VERCEL`, `RAILWAY_ENVIRONMENT`, `PRODUCTION`), and `debug=True` is gated behind `FLASK_DEBUG=1`.
- **No Credential Exposure:** Verified in automated tests that secrets/keys are never echoed in API responses.
