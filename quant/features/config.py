"""Configuration constants for Phase 3 quantitative feature engineering."""
from dataclasses import dataclass, field

FEATURE_VERSION = 'v1.0.0'
LABEL_VERSION = 'v1.0.0'


@dataclass(frozen=True)
class FeatureConfig:
    feature_version: str = FEATURE_VERSION
    label_version: str = LABEL_VERSION
    primary_timeframe: str = '5m'
    return_periods: tuple[int, ...] = (1, 2, 3, 5, 10, 12, 20, 40)
    sma_windows: tuple[int, ...] = (5, 10, 20, 50, 100, 200)
    ema_windows: tuple[int, ...] = (5, 9, 10, 20, 30, 50, 100, 200)
    rsi_periods: tuple[int, ...] = (7, 14, 21)
    atr_periods: tuple[int, ...] = (7, 14, 21)
    stat_windows: tuple[int, ...] = (5, 10, 20, 40, 60)
    vol_regime_window: int = 120
    vol_regime_quantiles: tuple[float, float, float] = (0.25, 0.75, 0.95)
    volume_profile_bins: int = 24
    # Intraday 5m horizons: 12 bars = 1h, 24 bars = 2h, 36 bars = 3h
    intraday_horizons: dict[str, int] = field(default_factory=lambda: {'1h': 12, '2h': 24, '3h': 36})
    neutral_atr_multiplier: float = 0.5
    max_null_pct_warning: float = 0.25
    eps: float = 1e-9
