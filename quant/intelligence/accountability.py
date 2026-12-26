"""
Immutable Prediction Accountability Matcher (Phase 5).
Matches stored `model_predictions` rows against completed future candles
WITHOUT ever overwriting the original prediction record.
"""
from datetime import timedelta, timezone
from decimal import Decimal
from typing import Any

from app import db
from app.models.data_engineering import HistoricalCandle
from app.models.ml_models import ModelPredictionRow, PredictionOutcomeRow

HORIZON_MINUTES = {'1h': 60, '2h': 120, '3h': 180}


def match_due_prediction_outcomes(neutral_band_pct: float = 0.0025) -> dict[str, Any]:
    """
    Find `model_predictions` rows without a `prediction_outcomes` entry whose
    target horizon candle is already completed in `historical_candles`, and record
    immutable outcomes separately.
    """
    subq = db.session.query(PredictionOutcomeRow.prediction_id)
    pending = ModelPredictionRow.query.filter(~ModelPredictionRow.id.in_(subq)).limit(500).all()

    matched = 0
    waiting = 0
    for pred in pending:
        mins = HORIZON_MINUTES.get(pred.horizon)
        if not mins or not pred.timestamp_utc:
            waiting += 1
            continue
        target_ts = pred.timestamp_utc + timedelta(minutes=mins)
        candle = (
            HistoricalCandle.query
            .filter(
                HistoricalCandle.symbol == pred.symbol,
                HistoricalCandle.timeframe == '5m',
                HistoricalCandle.timestamp_utc >= target_ts,
                HistoricalCandle.timestamp_utc <= target_ts + timedelta(minutes=10),
            )
            .order_by(HistoricalCandle.timestamp_utc.asc())
            .first()
        )
        if candle is None:
            waiting += 1
            continue

        entry_p = float(pred.reference_price)
        actual_p = float(candle.close)
        if entry_p <= 0:
            waiting += 1
            continue

        actual_ret = (actual_p - entry_p) / entry_p
        if actual_ret > neutral_band_pct:
            actual_dir = 'UP'
        elif actual_ret < -neutral_band_pct:
            actual_dir = 'DOWN'
        else:
            actual_dir = 'NEUTRAL'

        db.session.add(PredictionOutcomeRow(
            prediction_id=pred.id,
            actual_price=Decimal(str(round(actual_p, 4))),
            actual_return=round(actual_ret, 6),
            actual_direction=actual_dir,
            direction_correct=(actual_dir == pred.predicted_direction),
            in_q10_q90_band=(float(pred.q10_return) <= actual_ret <= float(pred.q90_return)),
            abs_error=round(abs(actual_ret - float(pred.q50_return)), 6),
        ))
        matched += 1

    if matched:
        db.session.commit()
    return {'matched': matched, 'waiting': waiting}
