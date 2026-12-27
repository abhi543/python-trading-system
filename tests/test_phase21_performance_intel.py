"""Unit & integration tests for Phase 21 Trading Performance Intelligence."""
from app import create_app
from quant.performance_intel.analytics import compute_performance_metrics
from quant.performance_intel.failure_analysis import analyze_trade_factors
from quant.performance_intel.optimization import ShadowCandidateRegistry, detect_performance_degradation
from quant.performance_intel.strategy_eval import classify_strategies


def test_empty_trades_returns_insufficient_data_honestly():
    m = compute_performance_metrics([])
    assert m['total_trades'] == 0
    assert m['status'] == 'INSUFFICIENT_DATA'
    assert m['net_pnl_inr'] == 0.0
    assert m['sufficient_sample'] is False


def test_metrics_gross_vs_net_drawdown_and_streaks():
    trades = [
        {'status': 'CLOSED', 'gross_pnl': 120.0, 'charges': 20.0},   # net +100
        {'status': 'CLOSED', 'gross_pnl': -30.0, 'charges': 20.0},   # net -50
        {'status': 'CLOSED', 'gross_pnl': -30.0, 'charges': 20.0},   # net -50
        {'status': 'CLOSED', 'gross_pnl': 220.0, 'charges': 20.0},   # net +200
    ]
    m = compute_performance_metrics(trades)
    assert m['total_trades'] == 4
    assert m['gross_pnl_inr'] == 280.0
    assert m['total_costs_inr'] == 80.0
    assert m['net_pnl_inr'] == 200.0
    assert m['win_rate_pct'] == 50.0
    assert m['profit_factor'] == 3.0
    assert m['max_drawdown_inr'] == 100.0
    assert m['max_consecutive_losses'] == 2


def test_strategy_classification_and_degradation_guard():
    small = [{'status': 'CLOSED', 'strategy_name': 'ALPHA', 'gross_pnl': 50.0, 'charges': 5.0}] * 5
    cls = classify_strategies(small, min_trades=20)
    assert cls['ALPHA']['classification'] == 'INSUFFICIENT_DATA'

    deg_small = detect_performance_degradation(compute_performance_metrics(small), min_trades=20)
    assert deg_small['status'] == 'INSUFFICIENT_DATA'

    bad = [{'status': 'CLOSED', 'strategy_name': 'WEAK', 'gross_pnl': -10.0, 'charges': 5.0}] * 25
    deg_bad = detect_performance_degradation(compute_performance_metrics(bad), min_trades=20)
    assert deg_bad['status'] == 'DEGRADATION_ALERT'
    assert deg_bad['auto_disable_strategy'] is False


def test_failure_analysis_and_shadow_registry():
    loss = analyze_trade_factors({'symbol': 'TCS.NS', 'gross_pnl': -20.0, 'charges': 25.0, 'net_pnl': -45.0, 'slippage_pct': 0.25, 'regime_mismatch': True})
    assert loss['outcome'] == 'LOSS'
    assert loss['causal_claim'] is False
    assert 'EXCESSIVE_SLIPPAGE' in loss['contributing_factors']
    assert 'MARKET_REGIME_MISMATCH' in loss['contributing_factors']

    reg = ShadowCandidateRegistry()
    c = reg.register(name='trail_1.2pct', params={'trailing_stop_distance_pct': 1.2}, rationale='Test wider trail')
    assert c['approval_status'] == 'PENDING_HUMAN_APPROVAL'
    assert c['auto_promoted'] is False


def test_phase21_api_routes_and_dashboard():
    app = create_app()
    c = app.test_client()
    assert c.get('/performance').status_code == 200
    assert c.get('/api/performance/v2/overview').status_code == 200
    assert c.get('/api/performance/v2/strategies').status_code == 200
    assert c.get('/api/performance/v2/models').status_code == 200
    h = c.get('/api/performance/v2/health')
    assert h.status_code == 200
    assert h.get_json()['auto_modify_live'] is False
    p = c.post('/api/performance/v2/candidates', json={'name': 'cand-api-1', 'params': {'x': 1}})
    assert p.status_code == 200
    assert p.get_json()['candidate']['auto_promoted'] is False
