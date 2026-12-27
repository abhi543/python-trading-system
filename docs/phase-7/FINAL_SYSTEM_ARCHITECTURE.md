# Final System Architecture — Phase 7

Unified **ALGO-TRADE Pro** architecture:
- **Vercel (Flask + Jinja2 + Lightweight Charts 4.1.3):** `/`, `/bot`, `/ai-lab`, `/market`, `/risk`, `/data-health` — lightweight reads directly from **Neon PostgreSQL**.
- **Local Python Worker (`start_market_worker.bat`):** Yahoo Finance ingestion, `CandleValidator`, `quant/features/`, `quant/models/`, `quant/intelligence/`, `quant/accountability/`.
- **Database:** Neon PostgreSQL at Alembic head `0005_phase6_accountability`.
- **Auth-Protected FastAPI (`app/fastapi_app.py`):** Worker/admin endpoints protected by `X-API-Key`.
- **Hard Rule:** Zero live broker order execution.
