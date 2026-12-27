# Phase 9 Audit — Reusable Infrastructure & New Additions

**Audit Date:** 2026-12-27 (IST)  
**Repository HEAD:** `9cfe4ee` (`main`, live on GitHub & Vercel)  
**Live Database:** Neon PostgreSQL (`alembic_version = 0005_phase6_accountability`)

## 1. Reused Existing Components (Zero Duplication)
- **Data & Calendar (Phase 2):** `historical_candles` (`39,991` rows), `market_indices` (`5,614` rows), `stock_master` (`50`), `sector_master` (`11`).
- **Indicators & Features (Phase 3):** `quant/features/` already computes EMAs/SMAs, RSI, MACD, ADX, Stochastic, Bollinger Bands, ATR, VWAP, OBV, CMF, relative volume, breadth, sector strength, cross-sectional ranks, and completed-bar `1h` multi-timeframe context (`299` columns).
- **ML & Intelligence (Phases 4–8):** `quant/models/` (5 direction + 3 quantile models), `quant/intelligence/` (ensembles, disagreement, regime, quality score, cost-aware ranking), `quant/accountability/` (outcome matcher, drift, champion/challenger), `quant/adaptive/` (10 regimes, Page-Hinkley, Platt/Isotonic, shrinkage ranker, threshold optimizer, 5-state quality gate).

## 2. New Phase 9 Components (`quant/multifactor/`)
- `factors.py` — Normalizes existing Phase 3 features into transparent bullish/bearish scores across **Trend**, **Momentum**, **Volume**, **Price Action**, **Volatility**, **Relative Strength**, and **Multi-Timeframe Alignment** (never claiming institutional order flow from OHLCV).
- `signal_engine.py` — Combines multi-factor scores with Phase 4–8 ML outputs into explicit `supporting` vs `contradicting` factor lists and 7 canonical research classifications (`STRONG_BUY_CANDIDATE`, `BUY_CANDIDATE`, `NEUTRAL`, `SELL_CANDIDATE`, `STRONG_SELL_CANDIDATE`, `NO_TRADE`, `INSUFFICIENT_DATA`).
- `levels.py` — Analytical entry zone, ATR/structure invalidation stop, T1/T2 target zones bounded by forecast quantiles, and net R:R after NSE intraday costs (`~0.1467%` round-trip).
- `lifecycle.py` — 7-state signal lifecycle transitions (`DETECTED` → `CLOSED`).
- `/signals` (`signals.html`) + `GET /api/platform/signals` reading real Neon PostgreSQL snapshots cleanly on Vercel.

## 3. Honest Limitations
- Dataset currently holds **5 IST trading days** (`nifty50_v1`). Factor weights are **equal/transparent configurable defaults**, NOT claimed to be walk-forward optimal until **30–90+ trading days** accumulate.
- Zero live broker execution; all signals are **research classifications only**.
