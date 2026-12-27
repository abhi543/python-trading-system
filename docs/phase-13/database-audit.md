# Database Audit — Phase 13

- Live Neon PostgreSQL revision: **`0005_phase6_accountability (head)`**.
- Data preserved intact: `stock_master` (50), `sector_master` (11), `historical_candles` (39,991), `market_indices` (5,614), `model_registry` (3), `model_predictions` (150), `opportunity_rankings` (150), `ensemble_registry` (3).
- Zero destructive migrations in Phase 13; all historical trading and prediction records remain untouched.
- `pyproject.toml` now explicitly lists `psycopg`, `psycopg-binary`, `psycopg2-binary`, and `openpyxl` (fixed Vercel startup 500 in `659aa58`).
