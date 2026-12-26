# Security & Reliability Audit — ALGO-TRADE Pro

> **Safety Note:** No credential or secret values were inspected, logged, or included in this report.

## 1. Findings Summary

| Severity | Area | Finding (Evidence) | Recommended Control |
|---|---|---|---|
| **CRITICAL** | Unprotected Endpoints | Zero authentication on all 30 `/api/*` endpoints, including destructive routes (`POST /api/complete-reset`, `POST /api/terminal/reset`, `POST /api/bot/stop-all`, `POST /api/order`, `GET /api/bot/daily-report/excel`) | Add session/JWT or API-key auth middleware; require strict admin auth for destructive and trading routes |
| **CRITICAL** | Ephemeral Data Loss | On Vercel serverless, `config.py` defaults to `sqlite:////tmp/trading.db`, which resets on container recycle/redeploy | Migrate production DB to managed PostgreSQL (e.g., Neon) via `DATABASE_URL` |
| **HIGH** | Hardcoded Secret Fallback | `config.py` uses `SECRET_KEY = os.environ.get('SECRET_KEY', 'trading-system-secret-key-change-me')` | Fail fast in production if `SECRET_KEY` is missing or weak; rotate keys periodically |
| **HIGH** | Cron Auth Gap | `/api/bot/cron` checks `CRON_SECRET` only if set; `.github/workflows/bot-cron.yml` sends **no** `Authorization` header | Make `CRON_SECRET` mandatory in production and pass it via GitHub Actions Secrets (`Bearer ${{ secrets.CRON_SECRET }}`) |
| **HIGH** | Stack Trace Exposure | `run.py` returns full `traceback.format_exc()` in HTTP 500 plain-text responses | Return generic JSON error + request ID in production; log stack traces server-side only |
| **MEDIUM** | Local Debug Mode | `run.py` runs `app.run(..., debug=True)` when executed directly | Gate `debug` behind explicit `FLASK_DEBUG=1` env flag |
| **MEDIUM** | No Request Validation | Endpoints call `request.get_json()` with ad-hoc casting (`float(...)`, `int(...)`) and minimal bounds checking | Migrate to Pydantic v2 schemas (in FastAPI) or Marshmallow validation with strict limits |
| **MEDIUM** | No Rate Limiting / CSRF | No rate limiting on expensive endpoints (`/api/bot/ai-scan-dry-run`, `/api/ai/predict/*`) | Add rate limiting (e.g., IP/token-based) and CSRF protection if cookie auth is used |
| **MEDIUM** | Dependency Drift | `pyproject.toml` omits `openpyxl>=3.1.2` (present in `requirements.txt`) and `requirements.txt` uses unpinned `>=` ranges | Pin exact lockfile versions (`uv.lock` or `pip-compile`) and run automated dependency auditing (`pip-audit`) |
| **LOW** | Missing Observability | Broad `try/except: pass` blocks in `app/__init__.py`, `ai_prediction_learner.py`, and `api.py` hide root causes | Replace with structured JSON logging and write feed/worker heartbeats to `system_health` |

## 2. Secrets Handling Check

- `.env` and `.env.local` exist locally and are listed in `.gitignore` (no secret values were read or printed).
- **Action Item:** Verify git history has never committed `.env` or API keys, and ensure Vercel/GitHub Actions store all future broker API keys strictly as encrypted secrets.

## 3. Target Security Posture (Before Live Trading)

1. Mandatory authentication (JWT/OIDC or API key) on all write/trading/reset/export endpoints.
2. Separate read-only viewer keys vs. execution keys (least privilege).
3. Mandatory TLS, strict CORS allowlist (only the Vercel frontend origin), and server-side secret validation at startup.
4. No live broker order placement without explicit user confirmation, kill-switch verification, and paper-trading sign-off.
