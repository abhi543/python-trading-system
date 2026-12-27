# Slippage Methodology — Phase 11

When real bid/ask quotes are unavailable (Yahoo Finance limitation), [liquidity_slippage.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/execution/liquidity_slippage.py) uses a configurable proxy (`4 bps` spread + volatility impact + participation impact × strategy multiplier) and explicitly labels output `mode = 'SIMULATED'`.
