# Historical Replay Methodology — Phase 6

[replay_engine.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/accountability/replay_engine.py) applies a strict causal timestamp mask (`all_ts <= target_ts_utc`) so zero future candles or future regime features can leak into historical reconstructions. Every output carries `record_type = 'HISTORICAL_REPLAY'` so it can never be mistaken for an original live prediction.
