# Trade Approval Rules — Phase 10

Every opportunity passes 10 checks in [approval_engine.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/risk/approval_engine.py): data quality, stop-loss validity, daily risk limits, sector exposure, position sizing, net profitability after NSE costs, net R:R, prediction quality, multi-factor confirmation, and market regime. **Hard Rule:** High AI confidence can **never** override a risk rejection.
