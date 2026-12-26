# Candle Validation Rules (Phase 2 — Days 3–4)

Implemented in [app/validation/candle_validator.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/app/validation/candle_validator.py) and [app/validation/nse_calendar.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/app/validation/nse_calendar.py).

| Rule | Condition | Action |
|---|---|---|
| **UTC Normalization** | Naive/non-UTC timestamps converted to UTC | Required for all storage |
| **Session & Holiday Check** | `09:15–15:30 IST`, Mon–Fri, excluding configured `DEFAULT_NSE_HOLIDAYS` (special sessions supported) | Rejected as `INVALID` |
| **Future Timestamp** | `timestamp_utc > now_utc + 60s` | Rejected as `INVALID` |
| **OHLC Invariants** | `open, high, low, close > 0`, `high >= max(open, close, low)`, `low <= min(open, close, high)`, `volume >= 0` | Rejected as `INVALID` |
| **Duplicate / Conflicting** | Duplicate `(symbol, timeframe, timestamp_utc)` | Flagged as `DUPLICATE` (distinguishes exact vs. conflicting) |
| **Unfinished Candles** | `is_complete == False` or `bar_end_utc > now_utc` | Flagged as `UNFINISHED`; excluded from finalized `valid_candles` |
| **Abnormal Volume** | `volume > 25×` rolling 20-bar median | **Retained** and flagged `SUSPICIOUS_VOLUME` |
| **Corporate Action Gap** | `|Δclose| >= 15%` | **Retained** and flagged `CORPORATE_ACTION_SUSPECT` |
| **Missing Intervals** | Expected session bar timestamp absent before `now_utc` | Recorded in `report.missing_intervals` |
| **Stale Feed** | Latest candle older than `2 × timeframe` during active market hours | Increments `stale_count` and logs `STALE` issue |

> **Calendar Note:** Verify `DEFAULT_NSE_HOLIDAYS` against the official annual NSE holiday circular and configure any special trading sessions (e.g., Muhurat trading) via `NSECalendar(special_sessions=...)`.
