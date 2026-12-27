# Risk Analysis — Phase 7

Dedicated `/risk` page backed by [position_risk.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/risk/position_risk.py) (`POST /api/platform/risk-calc`): computes position value, capital allocation %, gross & net loss/gain, realistic NSE intraday charges (~`0.1467%` round-trip), net risk/reward ratio, and explicit warnings for concentration (>25%), elevated loss (>2% capital), and weak R:R (<1.5:1).
