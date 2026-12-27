# Signal Generation Methodology — Phase 9

[signal_engine.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/multifactor/signal_engine.py) combines normalized factor scores with ML probability edge (`prob_up - prob_down`) using transparent **equal default weights** (never claiming unvalidated weights are optimal). Outputs `STRONG_BUY_CANDIDATE`, `BUY_CANDIDATE`, `NEUTRAL`, `SELL_CANDIDATE`, `STRONG_SELL_CANDIDATE`, `NO_TRADE`, or `INSUFFICIENT_DATA` along with supporting and contradicting factor lists.
