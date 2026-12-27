"""Automated tests for Phase 6 Forecast Accountability, Drift, Learning, Replay & Paper Ledger."""
import os
import tempfile

import numpy as np
import pandas as pd
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from quant.accountability.champion_challenger import ChampionChallengerGate, check_retraining_trigger
from quant.accountability.drift_engine import ComprehensiveDriftEngine
from quant.accountability.evaluator import (
    evaluate_accountability_records,
    evaluate_no_trade_decisions,
    reliability_diagram_bins,
)
from quant.accountability.outcome_matcher import evaluate_single_outcome
from quant.accountability.paper_tracker import PaperPerformanceTracker
from quant.accountability.replay_engine import replay_timestamp_slice


def test_outcome_matcher_pure_calculations():
    res = evaluate_single_outcome(100.0, 101.0, path_highs=[101.5], path_lows=[99.8], predicted_direction='UP', q10_return=-0.005, q50_return=0.008, q90_return=0.015)
    assert res['outcome_status'] == 'COMPLETED'
    assert res['actual_direction'] == 'UP'
    assert res['direction_correct'] is True
    assert res['in_q10_q90_band'] is True
    assert res['mfe'] > 0 and res['mae'] < 0
    assert evaluate_single_outcome(0.0, 100.0)['outcome_status'] == 'INVALID_DATA'


def test_accountability_evaluator_and_no_trade_audit():
    rows = [
        {'actual_return': 0.006, 'q10_return': -0.002, 'q50_return': 0.004, 'q90_return': 0.010, 'predicted_direction': 'UP', 'actual_direction': 'UP', 'decision_status': 'UP_CANDIDATE'},
        {'actual_return': -0.008, 'q10_return': -0.010, 'q50_return': 0.002, 'q90_return': 0.005, 'predicted_direction': 'UP', 'actual_direction': 'DOWN', 'decision_status': 'NO_TRADE'},
    ]
    ev = evaluate_accountability_records(rows, min_samples=30)
    assert ev['status'] == 'INSUFFICIENT_DATA'
    assert ev['directional_accuracy'] == 0.5
    nt = evaluate_no_trade_decisions(rows, big_move_pct=0.005)
    assert nt['count'] == 1
    assert nt['avoided_wrong_dir_rate'] == 1.0
    bins = reliability_diagram_bins(np.array([0.7, 0.72, 0.4]), np.array([1, 0, 0]))
    assert len(bins) >= 1


def test_drift_engine_ks_and_psi():
    eng = ComprehensiveDriftEngine(min_samples=100)
    assert eng.assess_overall_health(sample_count=5)['status'] == 'INSUFFICIENT_DATA'
    rng = np.random.default_rng(1)
    ref = rng.normal(0.0, 1.0, 300)
    shifted = rng.normal(2.5, 1.0, 300)
    fd = eng.detect_feature_drift({'rsi': ref}, {'rsi': shifted})
    assert len(fd['alerts']) == 1
    health = eng.assess_overall_health(sample_count=300, feature_alerts=fd['alerts'])
    assert health['status'] == 'DEGRADED'


def test_champion_challenger_never_auto_promotes():
    gate = ChampionChallengerGate(min_test_samples=200)
    rej = gate.evaluate_challenger({'log_loss': 1.10, 'brier_score': 0.66}, {'log_loss': 1.099, 'brier_score': 0.67, 'net_expectancy_pct': -0.1}, test_sample_count=50)
    assert rej['eligible_for_approval'] is False
    assert rej['auto_promote'] is False
    assert rej['recommended_status'] == 'REJECTED'

    ok = gate.evaluate_challenger({'log_loss': 1.10, 'brier_score': 0.66}, {'log_loss': 1.05, 'brier_score': 0.63, 'net_expectancy_pct': 0.15}, test_sample_count=500)
    assert ok['eligible_for_approval'] is True
    assert ok['auto_promote'] is False  # HARD RULE
    assert check_retraining_trigger(15, 'HEALTHY')['should_retrain'] is True


def test_historical_replay_is_causal_and_labeled():
    df = pd.DataFrame({
        'symbol': ['TCS.NS', 'TCS.NS'],
        'timestamp_utc': pd.to_datetime(['2026-12-22 04:00:00Z', '2026-12-22 05:00:00Z']),
        'ret_1': [0.002, 0.05],
        'ret_5': [0.003, 0.05],
    })
    rep = replay_timestamp_slice(df, pd.Timestamp('2026-12-22 04:00:00Z'))
    assert rep['record_type'] == 'HISTORICAL_REPLAY'
    assert rep['rows'] == 1


def test_paper_tracker_accounting_and_costs():
    pt = PaperPerformanceTracker(starting_capital=20000.0)
    t1 = pt.simulate_trade('TCS.NS', 'LONG', 1000.0, 1010.0, 5)
    assert t1['gross_pnl'] == 50.0
    assert t1['transaction_costs'] > 0
    assert t1['net_pnl'] < t1['gross_pnl']
    summary = pt.summarize_portfolio([t1])
    assert summary['hypothetical'] is True
    assert summary['ending_equity'] > 20000.0


def test_alembic_0005_upgrade_and_downgrade():
    with tempfile.TemporaryDirectory() as tmp:
        db_path = os.path.join(tmp, 'p6.db')
        cfg = Config('alembic.ini')
        cfg.set_main_option('script_location', 'migrations')
        cfg.cmd_opts = type('Opts', (), {'x': [f'db_url=sqlite:///{db_path}']})()
        command.upgrade(cfg, 'head')
        command.downgrade(cfg, '0004_phase5_intelligence')
        command.upgrade(cfg, 'head')


def test_phase6_apis_auth_and_flask_regression():
    from app.fastapi_app import app as fa_app
    from app import create_app

    os.environ['WORKER_API_KEY'] = 'test-worker-key-p6'
    tc = TestClient(fa_app)
    assert tc.get('/api/accountability/overview').status_code in (401, 403)
    h = {'X-API-Key': 'test-worker-key-p6'}
    for path in ('/api/accountability/overview', '/api/monitoring/drift', '/api/learning/status', '/api/paper/performance'):
        assert tc.get(path, headers=h).status_code == 200

    fc = create_app().test_client()
    for path in ('/', '/bot', '/ai-lab', '/health'):
        assert fc.get(path).status_code == 200
