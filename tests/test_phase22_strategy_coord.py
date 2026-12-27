"""Unit & integration tests for Phase 22 Adaptive Strategy Coordinator."""
from app import create_app
from quant.strategy_coord.coordinator import (
    coordinate_signals,
    evaluate_no_trade_conditions,
    score_and_rank_strategies,
)


def test_strategy_ranking_caps_score_and_selects_one_primary():
    ranked = score_and_rank_strategies(regime_label='STRONG_BULLISH', volatility_state='NORMAL_VOLATILITY')
    primaries = [r for r in ranked if r['role'] == 'PRIMARY_STRATEGY']
    assert len(primaries) == 1
    # Conservative cap because Phase 21 evidence is INSUFFICIENT_DATA
    assert all(r['suitability_score'] <= 68.0 for r in ranked)
    short = next(r for r in ranked if r['strategy_id'] == 'TREND_FOLLOWING_SHORT')
    assert short['role'] == 'DISABLED_STRATEGY'


def test_no_trade_conditions_trigger_properly():
    nt = evaluate_no_trade_conditions(
        regime_label='TRANSITION',
        volatility_state='HIGH_VOLATILITY',
        mtf_alignment='CONFLICTED',
        data_stale=True,
        trading_days=5,
    )
    assert nt['no_trade'] is True
    assert len(nt['reasons']) >= 4
    assert nt['practice_history_warning'] is True


def test_signal_coordination_dedupes_family_and_resolves_conflicts():
    # Two correlated BULL_TREND strategies should count as 1 unique family
    res = coordinate_signals([
        {'strategy_id': 'TREND_FOLLOWING_LONG', 'symbol': 'RELIANCE.NS', 'direction': 'BUY'},
        {'strategy_id': 'MOMENTUM_CONTINUATION', 'symbol': 'RELIANCE.NS', 'direction': 'BUY'},
        # Conflicting stock
        {'strategy_id': 'TREND_FOLLOWING_LONG', 'symbol': 'TCS.NS', 'direction': 'BUY'},
        {'strategy_id': 'TREND_FOLLOWING_SHORT', 'symbol': 'TCS.NS', 'direction': 'SELL'},
    ])
    assert res['RELIANCE.NS']['coordinated_decision'] == 'BUY_COORDINATED'
    assert res['RELIANCE.NS']['unique_bull_families'] == 1
    assert res['TCS.NS']['coordinated_decision'] == 'NO_TRADE'
    assert res['TCS.NS']['risk_engine_final_authority'] is True


def test_phase22_api_routes_and_dashboard():
    app = create_app()
    c = app.test_client()
    assert c.get('/coordinator').status_code == 200
    assert c.get('/api/coordination/v2/overview').status_code == 200
    assert c.get('/api/coordination/v2/registry').status_code == 200
    h = c.get('/api/coordination/v2/health')
    assert h.status_code == 200
    assert h.get_json()['risk_engine_final_authority'] is True
    co = c.post('/api/coordination/v2/coordinate', json={
        'signals': [
            {'strategy_id': 'TREND_FOLLOWING_LONG', 'symbol': 'INFY.NS', 'direction': 'BUY'},
            {'strategy_id': 'TREND_FOLLOWING_SHORT', 'symbol': 'INFY.NS', 'direction': 'SELL'},
        ]
    })
    assert co.status_code == 200
    assert co.get_json()['decisions']['INFY.NS']['coordinated_decision'] == 'NO_TRADE'
