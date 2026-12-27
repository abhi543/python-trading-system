"""
5-State Prediction Quality Gate (Phase 8).
Distinguishes ordinary forecasts from actionable research candidates:
  HIGH_QUALITY, MODERATE_QUALITY, LOW_QUALITY, NO_TRADE, INSUFFICIENT_DATA
High confidence alone NEVER yields HIGH_QUALITY.
"""
from typing import Any


def evaluate_quality_gate(
    calibrated_conf: float,
    agreement_score: float,
    quality_score: float,
    net_return_est_pct: float,
    trading_days_history: int,
    data_quality_status: str = 'VALID',
    health_status: str = 'INSUFFICIENT_DATA',
    min_days: int = 20,
) -> dict[str, Any]:
    reasons: list[str] = []

    if trading_days_history < min_days or health_status == 'INSUFFICIENT_DATA':
        return {
            'gate_status': 'INSUFFICIENT_DATA',
            'reasons': [f'Only {trading_days_history} trading days (minimum {min_days} required)'],
            'actionable': False,
        }
    if data_quality_status not in ('VALID', 'OK', 'DELAYED'):
        return {'gate_status': 'NO_TRADE', 'reasons': [f'Data quality issue: {data_quality_status}'], 'actionable': False}
    if health_status in ('DEGRADED', 'SUSPENDED'):
        return {'gate_status': 'NO_TRADE', 'reasons': [f'Model health is {health_status}'], 'actionable': False}
    if net_return_est_pct <= 0:
        reasons.append('Estimated move does not cover NSE intraday costs')
        return {'gate_status': 'NO_TRADE', 'reasons': reasons, 'actionable': False}

    if calibrated_conf >= 0.65 and agreement_score >= 0.75 and quality_score >= 75.0:
        return {'gate_status': 'HIGH_QUALITY', 'reasons': ['Passed confidence, agreement, cost, and evidence gates'], 'actionable': True}
    if calibrated_conf >= 0.55 and agreement_score >= 0.60 and quality_score >= 55.0:
        return {'gate_status': 'MODERATE_QUALITY', 'reasons': ['Meets baseline evidence; treat with standard risk controls'], 'actionable': True}

    if calibrated_conf < 0.55:
        reasons.append('Calibrated confidence below 55%')
    if agreement_score < 0.60:
        reasons.append('Model agreement below 60%')
    if quality_score < 55.0:
        reasons.append('Overall quality score below 55')
    return {'gate_status': 'LOW_QUALITY', 'reasons': reasons or ['Weak evidence'], 'actionable': False}
