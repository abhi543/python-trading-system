# Champion / Challenger Policy — Phase 6

Hard governance rules enforced in [champion_challenger.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/accountability/champion_challenger.py):
- `auto_promote = False` **always**.
- Challenger must beat champion on unseen test data (`min_test_samples = 200`, `min_logloss_improvement = 0.005`, `max_brier_regression = 0.005`, `net_expectancy_pct >= 0.0`).
- Every approve/reject/rollback decision is logged immutably in `model_promotion_history`.
- Previous production models are retained for instant rollback.
