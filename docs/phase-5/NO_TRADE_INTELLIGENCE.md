# NO-TRADE Intelligence — Phase 5

[no_trade.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/intelligence/no_trade.py) evaluates 9 explicit reason codes:

- `LOW_DIRECTIONAL_EDGE`
- `MODEL_DISAGREEMENT`
- `HIGH_FORECAST_UNCERTAINTY`
- `POOR_REGIME_RELIABILITY`
- `LOW_EXPECTED_NET_RETURN`
- `STALE_MARKET_DATA`
- `INSUFFICIENT_FEATURES`
- `MODEL_DRIFT`
- `INSUFFICIENT_HISTORICAL_EVIDENCE`

It also returns four separate boolean flags (`directionally_promising`, `statistically_reliable`, `economically_attractive`, `eligible_for_research`) so weak or untested forecasts are never misleadingly labeled as `BUY` or `SELL`.
