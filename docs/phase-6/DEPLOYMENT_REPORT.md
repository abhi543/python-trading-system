# Deployment Report — Phase 6

- **Database:** Neon PostgreSQL upgraded cleanly `0004_phase5_intelligence -> 0005_phase6_accountability (head)` (10 new additive tables).
- **Web Frontend:** Vercel Flask app remains lightweight (zero heavy ML dependencies); `/ai-lab` reads directly from Neon via `/api/ai-lab/accountability`.
- **Background Jobs:** Local laptop worker (`start_market_worker.bat`) runs ingestion without duplicating Vercel/GitHub schedules; outcome matching and retraining run strictly off the web request lifecycle.
