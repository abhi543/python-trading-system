"""Configuration & canonical output schema for Phase 14 multi-horizon forecasting."""
from dataclasses import dataclass, asdict
from typing import Any

# Canonical 4 horizons on 5-minute bars (same Asia/Kolkata trading session)
HORIZON_LABELS: tuple[str, ...] = ('30M', '1H', '2H', '3H')
HORIZON_BARS: dict[str, int] = {
    '30M': 6,
    '1H': 12,
    '2H': 24,
    '3H': 36,
}

# Direction classes (aligned with Phase 4 numeric ordering: 0=DOWN, 1=NEUTRAL, 2=UP)
DIRECTION_LABELS: tuple[str, ...] = ('BEARISH', 'NEUTRAL', 'BULLISH')
DIRECTION_TO_IDX: dict[str, int] = {'BEARISH': 0, 'NEUTRAL': 1, 'BULLISH': 2}
IDX_TO_DIRECTION: dict[int, str] = {0: 'BEARISH', 1: 'NEUTRAL', 2: 'BULLISH'}

# Excluded metadata / target columns when extracting model features
EXCLUDED_FEATURE_COLS: frozenset[str] = frozenset({
    'symbol', 'sector', 'timeframe', 'timestamp_utc', 'feature_version',
    'open', 'high', 'low', 'close', 'volume',
    'session_date_ist', 'future_close', 'future_return', 'direction_idx',
    'direction', 'target_status',
})


@dataclass(frozen=True)
class ForecastConfig:
    """Configurable thresholds grounded in NSE intraday round-trip cost assumptions."""
    dataset_version: str = 'nifty50_v1'
    model_version: str = 'phase14-v1'
    # Cost-aware neutral thresholds per horizon (fraction, e.g. 0.0015 = 0.15%)
    # Round-trip MIS cost + slippage is ~0.09%-0.11%; neutral band keeps noise out.
    neutral_threshold_30m: float = 0.0015
    neutral_threshold_1h: float = 0.0020
    neutral_threshold_2h: float = 0.0025
    neutral_threshold_3h: float = 0.0030
    # Calibration & freshness guards
    stale_after_minutes: int = 30
    min_trading_days_for_promotion: int = 30
    interval_alpha: float = 0.10  # 10th / 90th percentile -> target 80% coverage

    def neutral_threshold_for(self, horizon: str) -> float:
        h = horizon.upper()
        if h == '30M':
            return self.neutral_threshold_30m
        if h == '1H':
            return self.neutral_threshold_1h
        if h == '2H':
            return self.neutral_threshold_2h
        if h == '3H':
            return self.neutral_threshold_3h
        raise ValueError(f'Unsupported horizon: {horizon}')

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def format_prediction_record(
    *,
    symbol: str,
    prediction_timestamp: str,
    data_timestamp: str,
    horizon: str,
    current_price: float,
    predicted_price: float,
    expected_change_percent: float,
    direction: str,
    probability_up: float,
    probability_down: float,
    probability_neutral: float,
    prediction_interval_lower: float,
    prediction_interval_upper: float,
    model_id: str,
    model_version: str,
    data_quality: str = 'VALID',
    calibrated: bool = False,
    status: str = 'PRACTICE_ONLY',
    reliability_label: str = 'INSUFFICIENT_DATA',
) -> dict[str, Any]:
    """Canonical Phase 14 prediction payload. Confidence is NOT a profit probability."""
    total_p = max(probability_up + probability_down + probability_neutral, 1e-9)
    p_up = round(float(probability_up / total_p), 4)
    p_dn = round(float(probability_down / total_p), 4)
    p_nt = round(max(0.0, 1.0 - p_up - p_dn), 4)
    confidence = round(max(p_up, p_dn, p_nt), 4)

    return {
        'symbol': symbol,
        'prediction_timestamp': prediction_timestamp,
        'data_timestamp': data_timestamp,
        'horizon': horizon.upper(),
        'current_price': round(float(current_price), 2),
        'predicted_price': round(float(predicted_price), 2),
        'expected_change_percent': round(float(expected_change_percent), 4),
        'direction': direction.upper(),
        'probability_up': p_up,
        'probability_down': p_dn,
        'probability_neutral': p_nt,
        'confidence': confidence,
        'confidence_note': 'Model directional score, NOT guaranteed probability of profit',
        'calibrated': bool(calibrated),
        'prediction_interval_lower': round(float(prediction_interval_lower), 2),
        'prediction_interval_upper': round(float(prediction_interval_upper), 2),
        'model_id': model_id,
        'model_version': model_version,
        'data_quality': data_quality,
        'reliability_label': reliability_label,
        'status': status,
    }
