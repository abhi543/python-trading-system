"""Automated unit, migration, API, and regression tests for Phase 5 Intelligence Engine."""
import os
import tempfile

import numpy as np
import pandas as pd
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from quant.intelligence.disagreement import compute_disagreement
from quant.intelligence.drift_monitor import ModelDriftMonitor, compute_psi
from quant.intelligence.ensemble import (
    build_ensemble_snapshot,
    combine_direction_probabilities,
    combine_return_quantiles,
    compute_validation_weights,
)
from quant.intelligence.model_selector import AdaptiveModelSelector
from quant.intelligence.no_trade import AdvancedNoTradeEngine
from quant.intelligence.opportunity_ranker import OpportunityRanker
from quant.intelligence.quality_scorer import compute_quality_score
from quant.intelligence.regime_detector import MarketRegimeDetector


def test_ensemble_probabilities_and_quantiles_valid():
    probs = {
        'baseline_majority': np.array([[1.0, 0.0, 0.0], [1.0, 0.0, 0.0]]),
        'logistic_regression': np.array([[0.2, 0.3, 0.5], [0.6, 0.2, 0.2]]),
        'lightgbm_direction': np.array([[0.1, 0.2, 0.7], [0.3, 0.5, 0.2]]),
    }
    quants = {
        'ridge_regression': {'q10': np.array([-0.004, -0.006]), 'q50': np.array([0.002, -0.002]), 'q90': np.array([0.008, 0.004])},
        'lightgbm_quantile': {'q10': np.array([-0.005, -0.007]), 'q50': np.array([0.003, -0.001]), 'q90': np.array([0.009, 0.005])},
    }
    val_ll = {'baseline_majority': 3.5, 'logistic_regression': 1.09, 'lightgbm_direction': 1.12}
    w = compute_validation_weights(val_ll)
    assert 'baseline_majority' not in w
    assert abs(sum(w.values()) - 1.0) < 1e-4

    snap = build_ensemble_snapshot(probs, quants, val_ll, method='val_logloss_weighted')
    p = snap['probabilities']
    assert p.shape == (2, 3)
    assert np.all(p >= 0.0) and np.all(p <= 1.0)
    assert np.allclose(p.sum(axis=1), 1.0, atol=1e-6)

    q = snap['quantiles']
    assert np.all(q['q10'] <= q['q50'])
    assert np.all(q['q50'] <= q['q90'])


def test_disagreement_flags_opposite_conflict():
    probs = {
        'm1': np.array([[0.1, 0.1, 0.8], [0.1, 0.1, 0.8]]),
        'm2': np.array([[0.7, 0.2, 0.1], [0.1, 0.2, 0.7]]),
    }
    dis = compute_disagreement(probs)
    assert dis['level'][0] == 'HIGH'
    assert bool(dis['hard_conflict'][0]) is True
    assert dis['level'][1] == 'LOW'


def test_regime_detector_handles_trends_and_uncertainty():
    det = MarketRegimeDetector()
    bull = pd.DataFrame({'breadth_pct_positive': [0.75] * 10, 'ret_5': [0.004] * 10, 'breadth_pct_above_ema20': [0.8] * 10, 'vol_std_20': [0.002] * 10})
    assert det.detect_from_snapshot(bull)['regime'] == 'BULLISH_TREND'

    high_vol = pd.DataFrame({'vol_std_20': [0.006] * 10, 'ret_5': [0.0] * 10})
    assert det.detect_from_snapshot(high_vol)['regime'] == 'HIGH_VOLATILITY'

    empty = pd.DataFrame()
    assert det.detect_from_snapshot(empty)['regime'] == 'TRANSITION'


def test_adaptive_selector_falls_back_on_small_sample():
    sel = AdaptiveModelSelector()
    res = sel.select('1h', 'BULLISH_TREND', {'logistic_regression': 1.09, 'lightgbm_direction': 1.11}, regime_sample_counts={'BULLISH_TREND': 20})
    assert res['fallback_used'] is True
    assert res['selection_mode'] == 'GLOBAL_FALLBACK'


def test_quality_scorer_and_advanced_no_trade():
    qs = compute_quality_score(0.45, 0.30, 0.25, 0.50, 0.02, -0.001, trading_days_history=5)
    assert 0.0 <= qs['quality_score'] <= 100.0
    assert qs['quality_band'] in ('LOW_RELIABILITY', 'WEAK_EVIDENCE')

    nt = AdvancedNoTradeEngine().evaluate(
        prob_down=0.30, prob_neutral=0.25, prob_up=0.45,
        q10_return=-0.005, q50_return=0.0005, q90_return=0.005,
        round_trip_cost_pct=0.0014, agreement_score=0.50,
        quality_score=qs['quality_score'], trading_days_history=5,
    )
    assert nt['decision_status'] == 'NO_TRADE'
    assert 'INSUFFICIENT_HISTORICAL_EVIDENCE' in nt['reason_codes']
    assert 'MODEL_DISAGREEMENT' in nt['reason_codes']
    assert 'LOW_DIRECTIONAL_EDGE' in nt['reason_codes']


def test_opportunity_ranker_cost_aware():
    ranker = OpportunityRanker()
    out = ranker.rank([
        {'symbol': 'A.NS', 'q10_return': -0.002, 'q50_return': 0.008, 'q90_return': 0.015, 'quality_score': 80, 'agreement_score': 0.9, 'decision_status': 'UP_CANDIDATE'},
        {'symbol': 'B.NS', 'q10_return': -0.02, 'q50_return': 0.0005, 'q90_return': 0.02, 'quality_score': 30, 'agreement_score': 0.4, 'decision_status': 'NO_TRADE'},
    ])
    assert out['all_ranked'][0]['symbol'] == 'A.NS'
    assert out['all_ranked'][0]['net_return_est_pct'] < out['all_ranked'][0]['gross_return_est_pct']
    assert len(out['bullish_candidates']) == 1
    assert len(out['no_trade']) == 1


def test_drift_monitor_insufficient_and_psi():
    mon = ModelDriftMonitor(min_samples=100)
    assert mon.assess_health(sample_count=5)['status'] == 'INSUFFICIENT_DATA'
    rng = np.random.default_rng(42)
    ref = rng.normal(0.0, 1.0, 500)
    shifted = rng.normal(2.0, 1.0, 500)
    psi = compute_psi(ref, shifted)
    assert psi > 0.35
    assert mon.assess_health(sample_count=500, feature_psi_map={'f1': psi})['status'] == 'DEGRADED'


def test_alembic_0004_upgrade_and_downgrade():
    with tempfile.TemporaryDirectory() as tmp:
        db_path = os.path.join(tmp, 'p5.db')
        cfg = Config('alembic.ini')
        cfg.set_main_option('script_location', 'migrations')
        cfg.cmd_opts = type('Opts', (), {'x': [f'db_url=sqlite:///{db_path}']})()
        command.upgrade(cfg, 'head')
        command.downgrade(cfg, '0003_phase4_models')
        command.upgrade(cfg, 'head')


def test_phase5_apis_auth_and_flask_regression():
    from app.fastapi_app import app as fa_app
    from app import create_app

    os.environ['WORKER_API_KEY'] = 'test-worker-key-p5'
    client = TestClient(fa_app)
    assert client.get('/api/intelligence/overview').status_code in (401, 403)
    headers = {'X-API-Key': 'test-worker-key-p5'}
    for path in ('/api/intelligence/overview', '/api/intelligence/regime', '/api/intelligence/ensemble'):
        assert client.get(path, headers=headers).status_code == 200

    flask_app = create_app()
    fc = flask_app.test_client()
    assert fc.get('/').status_code == 200
    assert fc.get('/bot').status_code == 200
    assert fc.get('/ai-lab').status_code == 200
    assert fc.get('/health').status_code == 200
