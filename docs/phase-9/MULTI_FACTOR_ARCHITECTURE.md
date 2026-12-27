# Multi-Factor Architecture — Phase 9

Reuses Phase 3 features (`299` columns) and Phases 4–8 ML/intelligence outputs without duplicating indicators:
- `quant/multifactor/factors.py` — Normalized `[-1, +1]` factor scores with missing-factor tracking
- `quant/multifactor/signal_engine.py` — Unified bullish/bearish evidence, supporting/contradicting lists, 7-state signals
- `quant/multifactor/levels.py` — Analytical entry zone, ATR invalidation stop, T1/T2 targets, net R:R
- `quant/multifactor/lifecycle.py` — 7-state lifecycle transitions
- `/signals` (`signals.html`) + `GET /api/platform/signals` (Neon PostgreSQL)
