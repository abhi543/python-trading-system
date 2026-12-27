# Phase 14 Feature Engineering

Reuses the validated Phase 3 feature matrix (`data/datasets/nifty50_v1/features.parquet`):
- **Price action:** Multi-horizon returns, candle body/wick ratios, gap %, rolling highs/lows, momentum.
- **Trend:** EMA 9/20/50, SMA 200 (excluded automatically when null fraction > 20%), slopes, MA spreads.
- **Momentum:** RSI, MACD, ROC, acceleration.
- **Volatility:** ATR, Bollinger width, realized volatility, expansion/contraction proxies.
- **Volume:** Relative volume, volume moving averages, VWAP-derived features.
- **Market context:** Nifty index returns, sector relative strength, cross-sectional ranks, breadth.

Excluded from ML inputs: identifiers, raw OHLCV, timestamps, targets, constant columns, and features with > 20% missing values.
