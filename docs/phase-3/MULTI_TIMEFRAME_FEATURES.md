# Multi-Timeframe & Temporal Features (`quant/features/temporal/__init__.py`)

- **IST Session Features (`Asia/Kolkata`):** `session_minute` (`0..375`), `session_progress` (`0..1`), `time_to_close_min`, session buckets (`is_opening_session`, `is_morning_session`, `is_midday_session`, `is_closing_session`), `day_of_week`, `month`, `gap_from_prev_close`, `intraday_ret_from_open`, and causal `intraday_hl_range_pct`.
- **Anti-Lookahead Multi-Timeframe Join (`align_higher_timeframe_completed_only`):**
  - Every HTF bar starting at `htf_ts` is shifted forward to `available_at_utc = htf_ts + htf_duration_seconds`.
  - `pd.merge_asof(..., direction='backward')` attaches **only** completed HTF candles (`available_at_utc <= base_ts`).
  - Proven via `test_htf_asof_alignment_strictly_completed_only`: a 1h bar starting at `03:45 UTC` is `NaN` at `04:40 UTC` and becomes visible only at `04:45 UTC`.
