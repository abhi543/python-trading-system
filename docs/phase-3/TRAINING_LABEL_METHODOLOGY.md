# Training Label Methodology (`quant/features/labels/__init__.py`)

Labels are generated **separately** from features (`future_return` is asserted absent from `features` in tests):
- **Primary Intraday Horizons (`5m` bars):** `1h = 12`, `2h = 24`, `3h = 36` completed bars **strictly within the same IST trading session**.
- **No Overnight Bridging:** Uses `close.groupby(sess).shift(-bars)`. Bars near market close without enough same-day bars are marked `INCOMPLETE_HORIZON` (`future_return = NaN`).
- **Volatility-Aware Direction Classes:** `neutral_threshold = clip(atr14_pct * 0.5 * sqrt(bars/12), 0.0015, 0.03)`.
  - `UP`: `future_return > threshold`
  - `DOWN`: `future_return < -threshold`
  - `NEUTRAL`: `|future_return| <= threshold`
- **Additional Columns:** `future_norm_return`, `future_realized_vol`, `label_status`, `label_version`.
