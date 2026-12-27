# Market Regime Engine — Phase 8

[regime_v2.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/adaptive/regime_v2.py) classifies backward-looking snapshots into: `STRONG_BULLISH`, `WEAK_BULLISH`, `SIDEWAYS`, `WEAK_BEARISH`, `STRONG_BEARISH`, `HIGH_VOLATILITY`, `LOW_VOLATILITY`, `VOLATILITY_EXPANSION`, `VOLATILITY_CONTRACTION`, `TREND_REVERSAL`, or `UNCERTAIN`. Never forces a regime when evidence is mixed.
