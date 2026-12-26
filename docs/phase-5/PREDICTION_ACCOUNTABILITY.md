# Prediction Accountability — Phase 5

[accountability.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/intelligence/accountability.py) matches historical `model_predictions` rows against completed future 5-minute candles in `historical_candles` once `1h` / `2h` / `3h` close, writing immutable rows into `prediction_outcomes` (`actual_price`, `actual_return`, `actual_direction`, `direction_correct`, `in_q10_q90_band`, `abs_error`). Original predictions are **never overwritten or deleted**.
