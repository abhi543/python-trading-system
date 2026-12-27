# Performance Report — Phase 7

- Heavy ML/feature libraries (`pyarrow`, `scikit-learn`, `lightgbm`, `scipy`, `joblib`) are isolated in `requirements-ml.txt` so Vercel serverless stays fast and small.
- Phase 4 full 50-stock × 3-horizon inference: **`216.7 ms`**.
- Phase 5 full intelligence evaluation: **`2.93 s`**.
- Phase 7 pages (`/market`, `/risk`, `/data-health`) execute lightweight indexed Neon queries or pure math in milliseconds.
