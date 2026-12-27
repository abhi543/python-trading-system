"""Unit & integration tests for Phase 14 Multi-Horizon AI Price Forecasting Engine."""
import numpy as np
import pandas as pd
import pytest

from app import create_app
from quant.forecasting.calibration import (
    compute_reliability_curve,
    evaluate_direction_metrics,
    evaluate_regression_and_intervals,
)
from quant.forecasting.config import ForecastConfig, HORIZON_BARS, format_prediction_record
from quant.forecasting.monitor import evaluate_model_health
from quant.forecasting.targets import build_session_aware_horizon_targets


def _make_two_session_df():
    """Create 2 symbols × 2 IST trading days × 40 5m bars."""
    rows = []
    for sym in ('RELIANCE.NS', 'TCS.NS'):
        px = 1000.0 if sym == 'RELIANCE.NS' else 3500.0
        for day in ('2026-12-23', '2026-12-24'):
            start = pd.Timestamp(f'{day} 03:45:00+00:00')  # 09:15 IST
            for i in range(40):
                ts = start + pd.Timedelta(minutes=5 * i)
                px = px * (1.0 + 0.0005 * ((i % 3) - 1))
                rows.append({
                    'symbol': sym,
                    'timestamp_utc': ts,
                    'open': px,
                    'high': px * 1.001,
                    'low': px * 0.999,
                    'close': px,
                    'volume': 10000 + i * 100,
                })
    # Intentionally add one duplicate bar to verify dedupe
    rows.append(dict(rows[0]))
    return pd.DataFrame(rows)


def test_session_aware_targets_no_overnight_leakage():
    df = _make_two_session_df()
    for h, bars in HORIZON_BARS.items():
        out = build_session_aware_horizon_targets(df, horizon=h, neutral_threshold=0.002)
        # Duplicate removed: 2 symbols * 2 days * 40 bars = 160 rows
        assert len(out) == 160
        # Last `bars` rows of EVERY (symbol, session_date_ist) must be invalid (never cross overnight)
        for (_, _), grp in out.groupby(['symbol', 'session_date_ist']):
            tail = grp.sort_values('timestamp_utc').tail(bars)
            assert (tail['target_status'] == 'INCOMPLETE_OR_OVERNIGHT').all()
            assert tail['future_return'].isna().all()


def test_prediction_record_probabilities_sum_to_one():
    rec = format_prediction_record(
        symbol='RELIANCE.NS',
        prediction_timestamp='2026-12-27T10:00:00+00:00',
        data_timestamp='2026-12-24T09:55:00+00:00',
        horizon='1H',
        current_price=1300.0,
        predicted_price=1306.5,
        expected_change_percent=0.5,
        direction='BULLISH',
        probability_up=0.60,
        probability_down=0.20,
        probability_neutral=0.20,
        prediction_interval_lower=1290.0,
        prediction_interval_upper=1320.0,
        model_id='test_model',
        model_version='phase14-v1',
    )
    total = rec['probability_up'] + rec['probability_down'] + rec['probability_neutral']
    assert abs(total - 1.0) < 1e-3
    assert rec['horizon'] == '1H'
    assert 'NOT guaranteed' in rec['confidence_note']


def test_calibration_and_interval_metrics():
    y_true = np.array([0, 1, 2, 0, 1, 2, 2, 0])
    probs = np.array([
        [0.7, 0.2, 0.1], [0.2, 0.6, 0.2], [0.1, 0.2, 0.7],
        [0.6, 0.3, 0.1], [0.3, 0.5, 0.2], [0.2, 0.2, 0.6],
        [0.1, 0.3, 0.6], [0.5, 0.3, 0.2],
    ])
    dm = evaluate_direction_metrics(y_true, probs)
    assert dm['accuracy'] == 1.0
    assert dm['balanced_accuracy'] == 1.0
    curve = compute_reliability_curve(y_true, probs, n_bins=5)
    assert len(curve) == 5

    yt = np.array([-0.004, 0.0, 0.003, 0.008])
    yp = np.array([-0.002, 0.001, 0.002, 0.005])
    lo = yp - 0.005
    hi = yp + 0.005
    rm = evaluate_regression_and_intervals(yt, yp, lo, hi)
    assert rm['interval_coverage_80pct'] == 1.0
    assert rm['mae'] > 0


def test_model_health_blocks_auto_retrain_and_flags_short_history():
    h = evaluate_model_health(
        horizon='30M',
        model_id='phase14_30m_test',
        trading_days=5,
        last_data_timestamp_utc='2026-12-24T09:55:00+00:00',
        out_of_sample_log_loss=1.12,
        baseline_log_loss=1.08,
        interval_coverage=0.81,
    )
    assert h['status'] == 'PRACTICE_ONLY'
    assert h['auto_retrain_enabled'] is False
    assert h['auto_promote_enabled'] is False
    assert any('INSUFFICIENT_HISTORY' in a for a in h['alerts'])
    assert any('UNDERPERFORMS_BASELINE' in a for a in h['alerts'])


def test_phase14_config_thresholds():
    cfg = ForecastConfig()
    assert cfg.neutral_threshold_for('30M') < cfg.neutral_threshold_for('3H')
    with pytest.raises(ValueError):
        cfg.neutral_threshold_for('99H')


def test_phase14_api_routes_and_dashboard():
    app = create_app()
    client = app.test_client()
    assert client.get('/forecasts').status_code == 200
    r_all = client.get('/api/forecasts')
    assert r_all.status_code == 200
    data_all = r_all.get_json()
    assert data_all['success'] is True
    assert data_all['total'] == 50
    assert data_all['production_ready'] is False

    r_sym = client.get('/api/forecast/RELIANCE')
    assert r_sym.status_code == 200
    assert set(r_sym.get_json()['forecasts'].keys()) == {'30M', '1H', '2H', '3H'}

    r_one = client.get('/api/forecast/RELIANCE/1H')
    assert r_one.status_code == 200
    assert r_one.get_json()['forecast']['horizon'] == '1H'

    assert client.get('/api/forecast-performance').status_code == 200
    r_health = client.get('/api/forecast-model-health')
    assert r_health.status_code == 200
    assert r_health.get_json()['auto_promote_enabled'] is False

    hist = client.get('/api/forecast-history/RELIANCE.NS')
    assert hist.status_code == 200
    assert hist.get_json()['success'] is True
