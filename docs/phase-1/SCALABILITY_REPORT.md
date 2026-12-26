# Scalability & Capacity Report — Nifty 50 (5-Min Cadence)

> **Distinction:** Values marked **[Measured]** come directly from this repository and local tests. Values marked **[Estimated]** are planning projections for the target 50-stock platform.

## 1. Current Baseline [Measured]

- Local SQLite DB (`trading.db`): **139 KB**.
- Static universe metadata: `nse_2000_stocks.json` (**260 KB**), `nse_stocks_list.py` (**205 KB**).
- Dry-run AI scan (`POST /api/bot/ai-scan-dry-run`): **12 stocks** with `ThreadPoolExecutor(max_workers=6)` completed in **~5–10 seconds** locally against Yahoo Finance.
- Single-stock prediction (`GET /api/ai/predict/RELIANCE.NS?horizon=30`): **<15 ms** compute time once candles are cached (HTTP fetch dominates latency).

## 2. Target Workload Assumptions [Estimated]

- **Universe:** 50 Nifty stocks + ~10 indices (`NIFTY 50`, `BANKNIFTY`, sectors, VIX).
- **Trading Calendar:** ~250 trading days/year × 375 minutes/day (`09:15–15:30 IST`).
- **Update Cadence:** Every **5 minutes** = **75 cycles/day** (`~18,750 cycles/year`).
- **Forecasts:** 50 stocks × 3 horizons (`1h`, `2h`, `3h`) × 75 cycles/day = **11,250 predictions/day** (`~2.8M rows/year`).

## 3. Storage Projections [Estimated]

| Dataset | Rows / Year | Est. Postgres Size / Year | Est. Parquet (Zstd) / Year |
|---|---|---|---|
| `5m` OHLCV (50 stocks + 10 indices) | ~1.1M | ~150 MB | ~25–35 MB |
| `1m` OHLCV (50 stocks, optional) | ~4.7M | ~650 MB | ~140–180 MB |
| Features (technical + volume + stat + market) | ~1.1M (on `5m`) | ~600 MB–1.0 GB | ~120–200 MB |
| `model_predictions` + `prediction_outcomes` | ~2.8M | ~600–900 MB | ~100–160 MB |
| `market_depth` (if 1s 5-depth captured later) | ~1.1B | **Not recommended raw in PG** | ~5–15 GB/yr |
| **Total (without raw 1s depth)** | **~5–10M** | **~2.0–2.8 GB/year** | **~0.4–0.6 GB/year** |

> **Takeaway:** Without 1-second order-book depth, the entire Nifty 50 platform easily fits in **under 3 GB/year** in PostgreSQL! Expensive clusters are **not** justified yet.

## 4. Processing, API & Inference Latency [Estimated]

| Operation | Per-Cycle Budget (5m = 300s) | Expected Time | Bottleneck |
|---|---|---|---|
| Fetch `5m` OHLCV (50 stocks via broker API/WS) | < 15s | 1–5s (WS/batch) or 10–20s (REST) | Provider rate limit |
| Data validation + feature engineering (vectorized pandas/Polars) | < 5s | 0.5–2.0s | CPU (single core sufficient) |
| Global LightGBM + XGBoost inference (3 horizons × 50 stocks) | < 2s | **50–250 ms** | Negligible |
| DB bulk upsert + verify due outcomes | < 5s | 0.2–1.0s | Network RTT to PG |
| **Total 5-minute worker cycle** | **300s** | **~3–20s (< 7% duty cycle)** | Market data provider |

- **Dashboard API reads:** Serving precomputed forecasts from Postgres (indexed `(symbol, horizon_min, ts_utc DESC)`) supports **100+ concurrent dashboard requests** comfortably at **< 50 ms** p95 on a single 1–2 vCPU FastAPI container.
- **Model retraining (weekly/monthly):** Training LightGBM/XGBoost across 2 years of `5m` bars (~1.8M rows × 40 features) takes **1–5 minutes** on 2–4 vCPUs / 4–8 GB RAM — easily run as an off-hours batch job.

## 5. Right-Sized Infrastructure Recommendation

- **Phase 2–3:** 1× **Neon Postgres** + 1× small Docker host (**1–2 vCPU, 2–4 GB RAM**) running FastAPI + 1 worker.
- **Do NOT buy** GPU instances, Kubernetes, Kafka, or dedicated Redis clusters until deep-learning experiments (LSTM/TFT) or high-frequency tick ingestion genuinely require them.
