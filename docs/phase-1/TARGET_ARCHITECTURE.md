# Target Architecture — Institutional Nifty 50 AI Quant Platform

## 1. End-to-End Architecture Diagram

```mermaid
flowchart TB
    subgraph EXT["1. Market Data Providers"]
        P1["Broker / Official NSE Feed (OHLCV + Indices)"]
        P2["Corporate Events & News Feed (Later)"]
        P3["Yahoo Finance Adapter (Dev / Fallback)"]
    end

    subgraph ING["2-3. Ingestion & Data Quality Layer"]
        INGW["Ingestion Worker (5m / 1m Scheduler)"]
        VAL["Data Validator (UTC, OHLC, Gaps, Staleness, Holidays)"]
    end

    subgraph STORE["4. Storage Layer"]
        PG[("PostgreSQL / TimescaleDB\n(16 Core Tables)")]
        PQ[("Parquet + Object Storage\n(Training Snapshots & Archives)")]
        RD[("Redis Cache\n(Optional Phase 4+)")]
    end

    subgraph FEAT["5. Feature Engineering"]
        FE["Vectorized Feature Engine\n(Technical, Volume, Statistical, Market/Cross-Sectional)"]
    end

    subgraph AI["6-9. Research Agents & Shared Global ML"]
        AG["Research Agents\n(Momentum, Volatility, Regime, Event)"]
        ML1["LightGBM (Global 50-Stock)"]
        ML2["XGBoost (Global 50-Stock)"]
        ML3["Logistic / Ridge Baseline"]
        MH["Multi-Horizon Heads\n(1h / 2h / 3h | P(Up) + Q10/Q50/Q90)"]
        ENS["Calibrated Ensemble Engine"]
    end

    subgraph GOV["10-11. Validation & Registry"]
        FV["Forecast Accountability\n(Auto-Verify Outcomes, Brier, MAE, Coverage)"]
        REG["Model Registry\n(model_versions / MLflow Later)"]
    end

    subgraph SERVE["12-14. Serving, UI & Monitoring"]
        API["FastAPI Backend (Auth + Pydantic v2 + OpenAPI)"]
        UI["Vercel Frontend (Existing Shell + 8 Target Sections)"]
        MON["Monitoring & Health\n(system_health, Structured Logs, Alerts)"]
    end

    P1 --> INGW
    P2 -.-> INGW
    P3 -.-> INGW
    INGW --> VAL
    VAL -->|"Valid Complete Bars"| PG
    VAL -->|"Archive"| PQ
    VAL -->|"Health Metrics"| MON

    PG --> FE
    PQ --> REG
    FE --> PG
    FE --> ML1 & ML2 & ML3
    FE --> AG

    ML1 & ML2 & ML3 --> MH
    AG --> ENS
    MH --> ENS
    REG -.->|"Champion Artifacts"| ML1 & ML2 & ML3

    ENS --> PG
    ENS -.-> RD
    PG --> FV
    FV -->|"Outcomes, Calibration & Drift"| PG
    FV --> MON

    PG --> API
    RD -.-> API
    API -->|"HTTPS REST"| UI
    MON --> PG
    MON --> API
```

## 2. Modularity Principles

- **Single Modular Monorepo (No Unnecessary Microservices):** Separate Python packages (`ingestion/`, `validation/`, `features/`, `models/`, `ensemble/`, `api/`, `worker/`) that can be unit-tested independently while deploying cleanly as one Docker image (`api` + `worker` commands).
- **Pluggable Providers:** `MarketDataProvider` abstract interface lets Phase 2 test with Yahoo/CSV fixtures and swap seamlessly to Zerodha/Upstox without touching validation, feature, or ML code.
- **Strict Separation of Serving vs. Compute:** The FastAPI server **never** scrapes market data or trains models during user HTTP requests; it serves precomputed snapshots written by the background worker.
- **Point-in-Time Correctness:** All timestamps stored in **UTC** (`TIMESTAMPTZ`); NSE session logic/UI conversion in **`Asia/Kolkata`**. Only completed bars enter training labels and live inference.
