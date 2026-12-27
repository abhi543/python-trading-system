"""Automated tests for Phase 8 Adaptive Intelligence & Continuous Model Improvement."""
import numpy as np
import pandas as pd

from app import create_app
from quant.adaptive.calibration_v2 import ChronologicalCalibrator
from quant.adaptive.drift_v2 import classify_drift_alert, page_hinkley_test
from quant.adaptive.quality_gate import evaluate_quality_gate
from quant.adaptive.regime_v2 import detect_regime_v2
from quant.adaptive.stock_ranker import rank_stocks_with_shrinkage
from quant.adaptive.threshold_optimizer import optimize_probability_threshold


def test_regime_v2_states():
    strong_bull = pd.DataFrame({'breadth_pct_positive': [0.8] * 5, 'ret_5': [0.004] * 5, 'vol_std_20': [0.002] * 5})
    assert detect_regime_v2(strong_bull)['regime'] == 'STRONG_BULLISH'

    exp_vol = pd.DataFrame({'vol_std_5': [0.005] * 5, 'vol_std_20': [0.002] * 5})
    assert detect_regime_v2(exp_vol)['regime'] == 'VOLATILITY_EXPANSION'

    assert detect_regime_v2(pd.DataFrame())['regime'] == 'UNCERTAIN'


def test_page_hinkley_and_alert_tiers():
    assert page_hinkley_test(np.array([0.1] * 10), min_samples=30)['status'] == 'INSUFFICIENT_DATA'
    series = np.concatenate([np.zeros(40), np.ones(60) * 0.5])
    res = page_hinkley_test(series, delta=0.01, threshold=0.5, min_samples=20)
    assert res['detected'] is True
    assert classify_drift_alert('CONCEPT_DRIFT', 0.4, 0.15, 0.35)['level'] == 'CRITICAL'
    assert classify_drift_alert('DATA_DRIFT', 0.2, 0.15, 0.35)['level'] == 'WARNING'
    assert classify_drift_alert('DATA_DRIFT', 0.05, 0.15, 0.35)['level'] == 'INFORMATIONAL'


def test_chronological_calibrator_platt_and_isotonic():
    rng = np.random.default_rng(42)
    probs = rng.dirichlet([1, 1, 1], size=120)
    y = rng.integers(0, 3, size=120)
    for method in ('platt', 'isotonic'):
        cal = ChronologicalCalibrator(method=method, min_samples=50).fit(probs, y)
        out = cal.transform(probs)
        assert out.shape == probs.shape
        assert np.all(out >= 0.0) and np.all(out <= 1.0)
        assert np.allclose(out.sum(axis=1), 1.0, atol=1e-5)


def test_shrinkage_stock_ranker_penalizes_small_samples():
    res = rank_stocks_with_shrinkage([
        {'symbol': 'LUCKY.NS', 'sample_count': 3, 'accuracy': 1.0, 'mae': 0.001},
        {'symbol': 'SOLID.NS', 'sample_count': 200, 'accuracy': 0.58, 'mae': 0.002},
    ], prior_accuracy=0.35, shrinkage_n=50.0, min_reliable_n=30)
    assert len(res['ranked_reliable']) == 1
    assert res['ranked_reliable'][0]['symbol'] == 'SOLID.NS'
    assert res['insufficient_evidence'][0]['symbol'] == 'LUCKY.NS'
    assert res['insufficient_evidence'][0]['shrunk_accuracy'] < 0.45


def test_threshold_optimizer_safe_fallback_and_gate():
    rng = np.random.default_rng(7)
    small = optimize_probability_threshold(rng.dirichlet([1, 1, 1], 50), rng.normal(0, 0.005, 50), default_threshold=0.55)
    assert small['recommended_threshold'] == 0.55
    assert small['status'] == 'INSUFFICIENT_DATA_RETAINED_DEFAULT'

    assert evaluate_quality_gate(0.90, 0.90, 90.0, 0.01, trading_days_history=5)['gate_status'] == 'INSUFFICIENT_DATA'
    assert evaluate_quality_gate(0.80, 0.85, 82.0, 0.005, trading_days_history=45, health_status='HEALTHY')['gate_status'] == 'HIGH_QUALITY'
    assert evaluate_quality_gate(0.80, 0.85, 82.0, -0.001, trading_days_history=45, health_status='HEALTHY')['gate_status'] == 'NO_TRADE'


def test_phase8_routes_and_regression():
    client = create_app().test_client()
    for path in ('/', '/bot', '/ai-lab', '/market', '/risk', '/data-health', '/adaptive', '/health'):
        assert client.get(path).status_code == 200, f'Failed {path}'
