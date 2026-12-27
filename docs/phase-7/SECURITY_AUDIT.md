# Security Audit — Phase 7

- Worker/admin FastAPI endpoints require `X-API-Key` (`app/security.py`).
- Secrets stored exclusively in `.env` / Vercel Environment Variables (never committed or printed).
- Flask `/api/platform/*` and `/api/ai-lab/*` expose read-only non-sensitive views or pure risk math with input validation and sanitized errors.
- Live broker execution is disabled completely.
