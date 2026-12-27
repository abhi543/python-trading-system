# Phase 15 Transition Detection
Implemented in `quant/regime/transitions.py`:
- Requires `min_persistence_bars = 2` consecutive bars in a candidate new trend regime before recording a `REGIME_TRANSITION` event (hysteresis anti-flicker).
- Emits `VOLATILITY_SHIFT` events when switching into/out of `HIGH_VOLATILITY`.
- Detected **15** confirmed market-level transitions across the 5-day dataset.
