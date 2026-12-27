# Multi-Horizon Allocation (Phase 19)
`detect_horizon_conflicts()` flags any stock where one horizon outputs `BUY_CANDIDATE` and another outputs `SELL_CANDIDATE`, blocking double allocation automatically (`status = 'CONFLICT_BLOCKED'`).
