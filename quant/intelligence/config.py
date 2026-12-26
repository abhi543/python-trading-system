"""Configuration constants for Phase 5 Prediction Intelligence Engine."""
from dataclasses import dataclass

# Canonical market regimes
REGIMES: tuple[str, ...] = (
    'BULLISH_TREND',
    'BEARISH_TREND',
    'SIDEWAYS',
    'HIGH_VOLATILITY',
    'LOW_VOLATILITY',
    'TRANSITION',
)

# Canonical advanced NO-TRADE reason codes
NO_TRADE_REASON_CODES: tuple[str, ...] = (
    'LOW_DIRECTIONAL_EDGE',
    'MODEL_DISAGREEMENT',
    'HIGH_FORECAST_UNCERTAINTY',
    'POOR_REGIME_RELIABILITY',
    'LOW_EXPECTED_NET_RETURN',
    'STALE_MARKET_DATA',
    'INSUFFICIENT_FEATURES',
    'MODEL_DRIFT',
    'INSUFFICIENT_HISTORICAL_EVIDENCE',
)

# Model health states
HEALTH_STATES: tuple[str, ...] = (
    'HEALTHY',
    'WARNING',
    'DEGRADED',
    'SUSPENDED',
    'INSUFFICIENT_DATA',
)


@dataclass(frozen=True)
class IntelligenceConfig:
    min_regime_samples: int = 200
    min_drift_samples: int = 100
    min_direction_prob: float = 0.55
    min_prob_margin: float = 0.08
    min_agreement_score: float = 0.55
    max_interval_width_pct: float = 0.06
    safety_cost_multiplier: float = 1.5
    min_quality_score: float = 55.0
    max_drift_psi: float = 0.25
    weight_smoothing: float = 0.15   # Shrinks learned weights toward uniform to avoid overfitting
    min_trading_days_evidence: int = 20
