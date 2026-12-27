"""
Phase 14 — Advanced Multi-Horizon AI Price Forecasting Engine.

Four independently evaluated intraday horizons on 5-minute NSE bars:
- 30M (6 bars)
- 1H  (12 bars)
- 2H  (24 bars)
- 3H  (36 bars)

Strictly research/decision-support only: no live order placement, no auto-promotion.
"""
from quant.forecasting.config import (
    HORIZON_BARS,
    HORIZON_LABELS,
    DIRECTION_LABELS,
    ForecastConfig,
)
from quant.forecasting.targets import build_session_aware_horizon_targets
from quant.forecasting.calibration import (
    compute_reliability_curve,
    evaluate_direction_metrics,
    evaluate_regression_and_intervals,
)
from quant.forecasting.monitor import evaluate_model_health

__all__ = [
    'HORIZON_BARS',
    'HORIZON_LABELS',
    'DIRECTION_LABELS',
    'ForecastConfig',
    'build_session_aware_horizon_targets',
    'compute_reliability_curve',
    'evaluate_direction_metrics',
    'evaluate_regression_and_intervals',
    'evaluate_model_health',
]
