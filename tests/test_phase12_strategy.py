"""Automated tests for Phase 12 Institutional Strategy Intelligence & Optimization."""
from app import create_app
from quant.strategy.adaptive_selector import recommend_strategy_for_regime
from quant.strategy.intelligence_score import compute_unified_intelligence_score
from quant.strategy.lifecycle import evaluate_strategy_promotion
from quant.strategy.metrics import evaluate_strategy_metrics
from quant.strategy.robustness import stress_test_strategy


def test_strategy_metrics_calculations():
    assert evaluate_strategy_metrics([])['status'] == 'INSUFFICIENT_DATA'
    m = evaluate_strategy_metrics([100.0, -50.0, 200.0, -40.0, 150.0], starting_capital=20000.0, min_samples=30)
    assert m['total_trades'] == 5
    assert m['winning_trades'] == 3 and m['losing_trades'] == 2
    assert m['net_profit'] == 360.0
    assert m['profit_factor'] > 3.0
    assert m['max_drawdown_pct'] > 0
    assert m['status'] == 'INSUFFICIENT_DATA'


def test_robustness_stress_test_and_fragility():
    res = stress_test_strategy([10.0, 12.0, -8.0, 11.0], extra_cost_per_trade=15.0, n_bootstrap=100)
    assert res['simulated'] is True
    assert res['fragile_to_costs'] is True
    assert res['stressed_net_profit'] < res['base_net_profit']


def test_lifecycle_never_auto_promotes_and_selector_safe():
    p = evaluate_strategy_promotion({'expectancy': 5.0, 'max_drawdown_pct': 3.0}, {'total_trades': 60, 'expectancy': 20.0, 'max_drawdown_pct': 4.0, 'net_profit': 1200.0}, min_trades=50)
    assert p['eligible_for_approval'] is True
    assert p['auto_promote'] is False
    bad = evaluate_strategy_promotion({'expectancy': 5.0, 'max_drawdown_pct': 3.0}, {'total_trades': 10, 'expectancy': 20.0, 'max_drawdown_pct': 4.0, 'net_profit': 200.0}, min_trades=50)
    assert bad['eligible_for_approval'] is False

    assert recommend_strategy_for_regime('TRANSITION', [])['decision'] == 'NO_STRATEGY_RECOMMENDED'
    act = recommend_strategy_for_regime('BULLISH_TREND', [{'name': 'S1', 'total_trades': 40, 'net_profit': 500, 'expectancy': 12.5}], min_trades=30)
    assert act['decision'] == 'STRATEGY_ACTIVE'


def test_unified_intelligence_score_risk_override():
    rej = compute_unified_intelligence_score(95, 0.95, True, 95, 0.01, risk_approved=False, trading_days_history=60)
    assert rej['decision'] == 'NO_TRADE' and rej['score'] == 0.0

    low = compute_unified_intelligence_score(80, 0.85, True, 80, 0.006, risk_approved=True, trading_days_history=5)
    assert low['decision'] == 'NO_TRADE'

    hi = compute_unified_intelligence_score(90, 0.90, True, 88, 0.008, risk_approved=True, trading_days_history=60)
    assert hi['decision'] == 'HIGH_QUALITY_OPPORTUNITY'


def test_phase12_routes_and_regression():
    client = create_app().test_client()
    for path in ('/', '/bot', '/ai-lab', '/market', '/risk', '/data-health', '/adaptive', '/signals', '/execution', '/strategy', '/health'):
        assert client.get(path).status_code == 200, f'Failed {path}'
