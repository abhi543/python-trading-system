# Dynamic Risk Adjustment (Phase 17)
- `size_multiplier` strictly clamped to `[0.0, 1.0]` (`can_increase_hard_limits = False`).
- Triggers: `HIGH_VOLATILITY` (`0.5x`), `TRANSITION`/`UNCERTAIN` (`0.6x`), `data_stale` (`0.5x`), `consensus_conflicts` (`0.5x`), `drawdown >= 1%` (`0.5x`), `drawdown >= 2%` (`TEMPORARILY_BLOCKED`), `consecutive_losses >= 3` (`TEMPORARILY_BLOCKED`), `broker_inconsistent` (`MANUAL_REVIEW_REQUIRED`).
