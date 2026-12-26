# Frontend Integration Plan — Phase 4

## Status

The existing Flask + Jinja2 application deployed on Vercel remains **completely intact and unmodified**:
- `/` — Trading Terminal (Lightweight Charts + Forecast card)
- `/bot` — Alpha AI Dashboard (paper trading + dry-run AI scan)
- `/health` — Service health check

## Why Heavy ML Stays Out of Vercel Serverless

Vercel serverless functions have strict bundle-size and cold-start limits. Packages such as `scikit-learn`, `scipy`, `joblib`, and `lightgbm` are isolated in `requirements-ml.txt` and executed via the local/worker FastAPI service.

## Ready-to-Wire UI Sections (API Contracts Complete)

All backend endpoints in [API_DOCUMENTATION.md](file:///c:/python/python_marathon/generalist/apps/complete/Trading/docs/phase-4/API_DOCUMENTATION.md) are ready for incremental frontend consumption:

1. **AI Market Overview** → `GET /api/predictions/market-overview` (counts of `UP_CANDIDATE`, `DOWN_CANDIDATE`, `NO_TRADE`, data health, timestamp)
2. **Nifty 50 AI Scanner** → `GET /api/predictions/latest` (sortable table with `1h`/`2h`/`3h` direction, `Q50`, confidence, decision status)
3. **Individual Stock AI Research** → `GET /api/predictions/{symbol}` (probabilities, `Q10`/`Q50`/`Q90` prices, NO-TRADE explanation)
4. **Model Intelligence** → `GET /api/models/registry`, `/api/models/performance` (model versions, validation/test metrics, calibration)
5. **Forecast Accountability** → `GET /api/predictions/{symbol}/history`, `/api/predictions/performance` (predicted vs. actual, including failed forecasts)
