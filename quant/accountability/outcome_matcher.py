"""
Hardened Outcome Matching Engine (Phase 6).
Pairs immutable `model_predictions` against completed future 5m candles respecting
IST session boundaries (09:15-15:30 IST). Never overwrites original predictions,
never mixes overnight moves into intraday horizons, and never marks missing data
as a prediction failure.
"""
from datetime import timedelta
from decimal import Decimal
from typing import Any
import numpy as np

from app import db
from app.models.data_engineering import HistoricalCandle
from app.models.ml_models import ModelPredictionRow, PredictionOutcomeRow

HORIZON_BARS = {'1h': 12, '2h': 24, '3h': 36}
HORIZON_MINUTES = {'1h': 60, '2h': 120, '3h': 180}


def evaluate_single_outcome(
    entry_price: float,
    future_close: float,
    path_highs: list[float] | None = None,
    path_lows: list[float] | None = None,
    predicted_direction: str = 'NEUTRAL',
    q10_return: float = -0.005,
    q50_return: float = 0.0,
    q90_return: float = 0.005,
    neutral_band_pct: float = 0.0025,
) -> dict[str, Any]:
    """Pure calculation helper (unit-testable without DB)."""
    if entry_price <= 0 or future_close <= 0:
        return {'outcome_status': 'INVALID_DATA'}

    actual_ret = (future_close - entry_price) / entry_price
    if actual_ret > neutral_band_pct:
        actual_dir = 'UP'
    elif actual_ret < -neutral_band_pct:
        actual_dir = 'DOWN'
    else:
        actual_dir = 'NEUTRAL'

    mfe = ((max(path_highs) - entry_price) / entry_price) if path_highs else None
    mae = ((min(path_lows) - entry_price) / entry_price) if path_lows else None

    return {
        'outcome_status': 'COMPLETED',
        'actual_price': round(future_close, 4),
        'actual_return': round(actual_ret, 6),
        'actual_direction': actual_dir,
        'direction_correct': bool(actual_dir == predicted_direction),
        'in_q10_q90_band': bool(q10_return <= actual_ret <= q90_return),
        'error': round(actual_ret - q50_return, 6),
        'abs_error': round(abs(actual_ret - q50_return), 6),
        'mfe': round(float(mfe), 6) if mfe is not None else None,
        'mae': round(float(mae), 6) if mae is not None else None,
    }


def match_pending_outcomes_in_db(neutral_band_pct: float = 0.0025, limit: int = 500) -> dict[str, Any]:
    """Idempotently match pending `model_predictions` rows against completed same-session candles."""
    subq = db.session.query(PredictionOutcomeRow.prediction_id)
    pending = ModelPredictionRow.query.filter(~ModelPredictionRow.id.in_(subq)).limit(limit).all()

    completed = 0
    missing = 0
    invalid = 0
    waiting = 0

    for pred in pending:
        mins = HORIZON_MINUTES.get(pred.horizon)
        if not mins or not pred.timestamp_utc:
            invalid += 1
            continue
        target_ts = pred.timestamp_utc + timedelta(minutes=mins)
        # Same-session check in UTC (NSE 03:45-10:00 UTC)
        pred_date = pred.timestamp_utc.date()
        if target_ts.date() != pred_date or (target_ts.hour * 60 + target_ts.minute) > (10 * 60 + 5):
            # Target would cross session close — never mix overnight!
            missing += 1
            continue

        path_candles = (
            HistoricalCandle.query
            .filter(
                HistoricalCandle.symbol == pred.symbol,
                HistoricalCandle.timeframe == '5m',
                HistoricalCandle.timestamp_utc > pred.timestamp_utc,
                HistoricalCandle.timestamp_utc <= target_ts + timedelta(minutes=5),
            )
            .order_by(HistoricalCandle.timestamp_utc.asc())
            .all()
        )
        if not path_candles or path_candles[-1].timestamp_utc < target_ts:
            waiting += 1
            continue

        target_c = path_candles[-1]
        res = evaluate_single_outcome(
            entry_price=float(pred.reference_price),
            future_close=float(target_c.close),
            path_highs=[float(c.high) for c in path_candles],
            path_lows=[float(c.low) for c in path_candles],
            predicted_direction=pred.predicted_direction,
            q10_return=float(pred.q10_return),
            q50_return=float(pred.q50_return),
            q90_return=float(pred.q90_return),
            neutral_band_pct=neutral_band_pct,
        )
        if res['outcome_status'] != 'COMPLETED':
            invalid += 1
            continue

        db.session.add(PredictionOutcomeRow(
            prediction_id=pred.id,
            actual_price=Decimal(str(res['actual_price'])),
            actual_return=res['actual_return'],
            actual_direction=res['actual_direction'],
            direction_correct=res['direction_correct'],
            in_q10_q90_band=res['in_q10_q90_band'],
            abs_error=res['abs_error'],
        ))
        completed += 1

    if completed:
        db.session.commit()
    return {
        'completed': completed,
        'waiting': waiting,
        'missing_same_session': missing,
        'invalid': invalid,
        'total_checked': len(pending),
    }
