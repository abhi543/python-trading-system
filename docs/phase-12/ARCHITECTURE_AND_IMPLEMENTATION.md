# Architecture and Implementation Report — Phase 12

Connects Phases 1–11 cleanly inside `quant/strategy/`:
- `metrics.py` — Complete strategy evaluation (win rate, profit factor, expectancy, Sharpe, Sortino, Calmar, max/avg drawdown, consecutive runs, sample-size status).
- `robustness.py` — Cost/slippage stress test & bootstrap Monte Carlo (`simulated = True`).
- `lifecycle.py` — 8-state lifecycle & Champion/Challenger promotion gate (`auto_promote = False`).
- `intelligence_score.py` — Non-duplicated Unified Trading Intelligence Score (0–100; Phase 10 risk rejection **always** overrides).
- `adaptive_selector.py` — Regime-aware strategy selection (returns `NO_STRATEGY_RECOMMENDED` on thin/uncertain data).
- `/strategy` (`strategy.html`) + `GET /api/platform/strategy`.
- Zero live broker orders.
