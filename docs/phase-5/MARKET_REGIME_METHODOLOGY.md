# Market Regime Methodology — Phase 5

[regime_detector.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/intelligence/regime_detector.py) classifies snapshots using **only backward-looking features** available at `timestamp_utc`:

- `BULLISH_TREND` — broad positive breadth, upward momentum, price above EMA20.
- `BEARISH_TREND` — broad negative breadth, downward momentum, price below EMA20.
- `SIDEWAYS` — balanced breadth, low directional score.
- `HIGH_VOLATILITY` — elevated rolling volatility (`vol_20 ≥ 0.0045`).
- `LOW_VOLATILITY` — compressed volatility (`vol_20 ≤ 0.0008`) & weak ADX.
- `TRANSITION` — conflicting or missing market signals (default safe state).

Regime detection is **not** assumed to be perfect; uncertain environments default to `TRANSITION`.
