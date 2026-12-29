"""
Model monitoring & degradation alerts for Phase 14.

Rules:
- NEVER automatically retrain or deploy a new model when accuracy dips.
- Clearly distinguish insufficient data, stale data, and statistically degraded models.
"""
import math
from datetime import datetime, timezone
from typing import Any


def evaluate_model_health(
    *,
    horizon: str,
    model_id: str,
    trading_days: int,
    last_data_timestamp_utc: str | None,
    out_of_sample_log_loss: float | None = None,
    baseline_log_loss: float | None = None,
    interval_coverage: float | None = None,
    stale_after_minutes: int = 30,
    min_days_for_promotion: int = 30,
) -> dict[str, Any]:
    """Return honest health status & alerts for one horizon model."""
    alerts: list[str] = []
    status = 'HEALTHY'

    age_minutes = None
    if last_data_timestamp_utc:
        try:
            ts = datetime.fromisoformat(last_data_timestamp_utc.replace('Z', '+00:00'))
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            age_minutes = round((datetime.now(timezone.utc) - ts).total_seconds() / 60.0, 1)
            if age_minutes > stale_after_minutes:
                alerts.append(f'DATA_STALE: latest candle is {age_minutes:.0f} min old (market may be closed)')
        except Exception:
            alerts.append('TIMESTAMP_PARSE_ERROR')
    else:
        alerts.append('NO_DATA_TIMESTAMP')

    if trading_days < min_days_for_promotion:
        status = 'PRACTICE_ONLY'
        alerts.append(
            f'INSUFFICIENT_HISTORY: {trading_days} trading days < {min_days_for_promotion} required for promotion'
        )

    if out_of_sample_log_loss is not None and baseline_log_loss is not None:
        if not (math.isfinite(out_of_sample_log_loss) and math.isfinite(baseline_log_loss)):
            if status == 'HEALTHY':
                status = 'DEGRADED'
            alerts.append('NON_FINITE_LOG_LOSS: invalid out-of-sample or baseline log_loss')
        elif out_of_sample_log_loss > baseline_log_loss + 0.02:
            if status == 'HEALTHY':
                status = 'DEGRADED'
            alerts.append(
                f'UNDERPERFORMS_BASELINE: log_loss {out_of_sample_log_loss:.4f} vs baseline {baseline_log_loss:.4f}'
            )

    if interval_coverage is not None:
        if not math.isfinite(interval_coverage):
            alerts.append('NON_FINITE_INTERVAL_COVERAGE')
        elif interval_coverage < 0.65 or interval_coverage > 0.95:
            alerts.append(f'INTERVAL_MISCALIBRATION: empirical coverage {interval_coverage * 100:.1f}% (target 80%)')

    return {
        'horizon': horizon.upper(),
        'model_id': model_id,
        'status': status,
        'trading_days': trading_days,
        'data_age_minutes': age_minutes,
        'auto_retrain_enabled': False,
        'auto_promote_enabled': False,
        'alerts': alerts,
    }
