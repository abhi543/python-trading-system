# Database Architecture Proposal — Nifty 50 Quant Platform

> **Phase 1 Status:** Design blueprint only. No production tables were created or migrated.

## 1. Current Database Evaluation

- **Current Engine:** SQLite (`trading.db` locally, 139 KB; `/tmp/trading.db` on Vercel serverless).
- **Existing Tables (11 models in `app/models/trading.py`):** `accounts`, `positions`, `trade_history`, `watchlist_items`, `terminal_account`, `terminal_positions`, `terminal_trade_history`, `alpha_trade_episodes`, `alpha_strategy_stats`, `alpha_daily_summaries`, `ai_prediction_logs`.
- **Verdict: Migrate for production.** SQLite on Vercel `/tmp` is **ephemeral** and cannot handle concurrent writes, time-series range queries across 50 stocks × multiple timeframes, or long-term ML accountability.
  - **Retain SQLite** only for quick local offline dev/unit tests if desired.
  - **Migrate production** to **PostgreSQL + TimescaleDB** (hypertables for time-series candles/features/predictions).
  - **Add Redis** later for hot 5-minute forecast snapshots and rate limiting.
  - **Add Parquet + Object Storage (S3/R2)** for immutable historical datasets & ML training snapshots.

## 2. Proposed Production Schema (16 Planned Tables)

All timestamps use **`TIMESTAMPTZ` (UTC)**. Monetary/price values use `NUMERIC(12, 4)` or `DOUBLE PRECISION`.

| # | Table | Primary Key | Key Columns & Data Types | Relationships | Indexing / Partitioning | Retention |
|---|---|---|---|---|---|---|
| 1 | `stock_master` | `symbol VARCHAR(24)` | `isin`, `company_name`, `sector_id INT`, `is_nifty50 BOOL`, `tick_size NUMERIC`, `lot_size INT`, `active BOOL`, `updated_at TIMESTAMPTZ` | FK `sector_id -> sector_master.sector_id` | Index `(is_nifty50, active)` | Permanent |
| 2 | `sector_master` | `sector_id SERIAL` | `sector_name VARCHAR(64) UNIQUE`, `nse_index_symbol VARCHAR(32)` | Referenced by `stock_master` | Unique `sector_name` | Permanent |
| 3 | `historical_candles` | `(symbol, timeframe, ts_utc)` | `open`, `high`, `low`, `close` (`NUMERIC(12,4)`), `volume BIGINT`, `traded_value NUMERIC(18,2)`, `vwap NUMERIC(12,4)`, `source VARCHAR(24)`, `is_complete BOOL` | FK `symbol -> stock_master` | **TimescaleDB hypertable** on `ts_utc` (7-day chunks); index `(timeframe, symbol, ts_utc DESC)` | 5y hot (`5m`/`15m`/`1h`/`1d`), archive `1m` to Parquet after 1y |
| 4 | `market_depth` | `(symbol, ts_utc)` | `bid_prices NUMERIC[]`, `ask_prices NUMERIC[]`, `bid_qtys BIGINT[]`, `ask_qtys BIGINT[]`, `spread NUMERIC(10,4)`, `imbalance FLOAT` | FK `symbol -> stock_master` | Hypertable on `ts_utc` (1-day chunks) | 30–90d hot; compress/archive to Parquet |
| 5 | `market_indices` | `(index_symbol, timeframe, ts_utc)` | `open`, `high`, `low`, `close`, `advances INT`, `declines INT`, `unchanged INT`, `india_vix FLOAT` | Standalone | Hypertable on `ts_utc`; index `(index_symbol, ts_utc DESC)` | 5y hot |
| 6 | `corporate_events` | `event_id BIGSERIAL` | `symbol`, `event_type VARCHAR(32)` (`DIVIDEND`, `SPLIT`, `EARNINGS`, `NEWS`), `event_date TIMESTAMPTZ`, `headline TEXT`, `adj_factor FLOAT`, `source VARCHAR(32)` | FK `symbol -> stock_master` | Index `(symbol, event_date DESC)` | Permanent |
| 7 | `technical_features` | `(symbol, timeframe, ts_utc, feature_ver)` | `ret_1/3/6/12/24`, `ema_dist_9/21/50/200`, `rsi_14`, `macd_hist`, `bb_pct_b`, `atr_pct`, `adx_14` (all `REAL`) | FK `symbol -> stock_master` | Hypertable on `ts_utc`; index `(symbol, timeframe, ts_utc DESC)` | 2y hot; older in Parquet |
| 8 | `volume_features` | `(symbol, timeframe, ts_utc, feature_ver)` | `rvol_20`, `vwap_dist`, `obv_slope`, `mfi_14`, `vol_zscore`, `vpoc_dist` (`REAL`) | FK `symbol -> stock_master` | Hypertable on `ts_utc` | 2y hot; older in Parquet |
| 9 | `statistical_features` | `(symbol, timeframe, ts_utc, feature_ver)` | `rolling_vol_20`, `skew_20`, `kurt_20`, `hurst_exp`, `autocorr_1/5`, `beta_nifty`, `zscore_close` (`REAL`) | FK `symbol -> stock_master` | Hypertable on `ts_utc` | 2y hot; older in Parquet |
| 10 | `market_features` | `(symbol, timeframe, ts_utc, feature_ver)` | `nifty_ret_6/12`, `sector_ret_6/12`, `rel_strength_nifty`, `rel_strength_sector`, `ad_ratio`, `regime_label VARCHAR(16)` | FK `symbol -> stock_master` | Hypertable on `ts_utc` | 2y hot; older in Parquet |
| 11 | `training_labels` | `(symbol, timeframe, ts_utc, horizon_min, label_ver)` | `fwd_return_pct REAL`, `fwd_log_ret REAL`, `direction SMALLINT` (`-1/0/+1`), `hit_upper BOOL`, `hit_lower BOOL`, `is_censored BOOL` | FK `symbol -> stock_master` | Hypertable on `ts_utc`; index `(horizon_min, ts_utc)` | 3y hot; Parquet snapshots per ML run |
| 12 | `model_predictions` | `prediction_id BIGSERIAL` | `symbol`, `model_version_id INT`, `ts_utc TIMESTAMPTZ`, `horizon_min SMALLINT` (`60/120/180`), `entry_price NUMERIC`, `pred_ret_pct REAL`, `prob_up REAL`, `prob_down REAL`, `q10_ret REAL`, `q50_ret REAL`, `q90_ret REAL`, `signal VARCHAR(12)`, `confidence REAL`, `top_drivers JSONB` | FK `symbol`, FK `model_version_id -> model_versions` | Hypertable on `ts_utc`; index `(symbol, horizon_min, ts_utc DESC)` | 3y hot |
| 13 | `prediction_outcomes` | `prediction_id BIGINT` | `verified_at TIMESTAMPTZ`, `actual_exit_price NUMERIC`, `actual_ret_pct REAL`, `direction_correct BOOL`, `abs_error_pct REAL`, `in_q10_q90_band BOOL`, `brier_score REAL` | PK/FK `prediction_id -> model_predictions` | Index `(verified_at DESC, direction_correct)` | 3y hot |
| 14 | `model_versions` | `model_version_id SERIAL` | `model_name VARCHAR(64)`, `algorithm VARCHAR(32)`, `horizon_min SMALLINT`, `feature_ver VARCHAR(24)`, `train_start/end TIMESTAMPTZ`, `val_metrics JSONB`, `artifact_uri TEXT`, `status VARCHAR(16)` (`CHAMPION`/`CHALLENGER`/`RETIRED`), `created_at TIMESTAMPTZ` | Referenced by `model_predictions` | Index `(horizon_min, status)` | Permanent |
| 15 | `agent_outputs` | `output_id BIGSERIAL` | `agent_name VARCHAR(48)`, `symbol`, `ts_utc TIMESTAMPTZ`, `horizon_min SMALLINT`, `score REAL`, `rationale TEXT`, `payload JSONB` | FK `symbol -> stock_master` | Hypertable on `ts_utc`; index `(agent_name, symbol, ts_utc DESC)` | 1y hot |
| 16 | `system_health` | `health_id BIGSERIAL` | `component VARCHAR(48)`, `ts_utc TIMESTAMPTZ`, `status VARCHAR(16)` (`OK`/`DEGRADED`/`DOWN`), `latency_ms REAL`, `error_rate REAL`, `details JSONB` | Standalone | Hypertable on `ts_utc`; index `(component, ts_utc DESC)` | 90d hot |

## 3. Existing Tables Migration Note

Keep existing `accounts`, `positions`, `trade_history`, `terminal_*`, and `alpha_*` tables intact in a legacy/paper-trading schema during transition. Map `ai_prediction_logs` into `model_predictions` + `prediction_outcomes` once Phase 2 Postgres is provisioned.
