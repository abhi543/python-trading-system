"""Unit & integration tests for Phase 16 Multi-Model Consensus Intelligence Engine."""
from app import create_app
from quant.consensus.adapters import adapt_ai_forecast, adapt_volume
from quant.consensus.correlation import compute_group_adjusted_weights
from quant.consensus.engine import evaluate_stock_horizon_consensus
from quant.consensus.schema import normalize_signal


def test_unavailable_source_never_treated_as_neutral():
    sig = adapt_ai_forecast('RELIANCE.NS', '1H', None)
    assert sig['direction'] == 'UNAVAILABLE'
    assert sig['reliability'] == 0.0
    v = adapt_volume('RELIANCE.NS', {}, 't0')
    assert v['direction'] == 'UNAVAILABLE'


def test_group_weight_caps_prevent_double_counting():
    w = compute_group_adjusted_weights(['AI_FORECAST', 'TECHNICAL', 'MARKET_REGIME', 'VOLUME', 'SECTOR', 'MARKET_BREADTH'])
    assert abs(sum(w.values()) - 1.0) < 1e-2
    assert (w['AI_FORECAST'] + w['TECHNICAL']) <= 0.42


def test_conflict_resolution_forces_no_trade():
    sigs = [
        normalize_signal(source='AI_FORECAST', symbol='X', timestamp='t', direction='BULLISH', strength=0.8, reliability=0.5, confidence=0.6),
        normalize_signal(source='TECHNICAL', symbol='X', timestamp='t', direction='BULLISH', strength=0.8, reliability=0.5, confidence=0.6),
        normalize_signal(source='MARKET_REGIME', symbol='X', timestamp='t', direction='BEARISH', strength=0.8, reliability=0.5, confidence=0.6),
        normalize_signal(source='VOLUME', symbol='X', timestamp='t', direction='BEARISH', strength=0.8, reliability=0.5, confidence=0.6),
    ]
    res = evaluate_stock_horizon_consensus(symbol='X', horizon='2H', signals=sigs, expected_gross_move_pct=0.50)
    assert res['decision'] == 'NO_TRADE'
    assert res['conflicts']
    assert res['risk_engine_override'] is False


def test_cost_filter_blocks_tiny_moves():
    sigs = [
        normalize_signal(source=s, symbol='X', timestamp='t', direction='BULLISH', strength=0.9, reliability=0.5, confidence=0.7)
        for s in ('AI_FORECAST', 'TECHNICAL', 'MARKET_REGIME', 'VOLUME', 'SECTOR', 'MARKET_BREADTH')
    ]
    res = evaluate_stock_horizon_consensus(symbol='X', horizon='30M', signals=sigs, expected_gross_move_pct=0.04)
    assert res['decision'] == 'NO_TRADE'
    assert res['clears_cost'] is False


def test_buy_candidate_when_aligned_and_clears_cost():
    sigs = [
        normalize_signal(source=s, symbol='X', timestamp='t', direction='BULLISH', strength=0.8, reliability=0.5, confidence=0.7)
        for s in ('AI_FORECAST', 'TECHNICAL', 'MARKET_REGIME', 'VOLUME', 'SECTOR', 'MARKET_BREADTH')
    ]
    res = evaluate_stock_horizon_consensus(symbol='X', horizon='2H', signals=sigs, expected_gross_move_pct=0.45)
    assert res['decision'] == 'BUY_CANDIDATE'
    assert res['trade_quality_status'] == 'EXPERIMENTAL'


def test_phase16_api_routes_and_dashboard():
    app = create_app()
    c = app.test_client()
    assert c.get('/consensus').status_code == 200
    assert c.get('/api/consensus/market').status_code == 200
    u = c.get('/api/consensus/universe?horizon=2H')
    assert u.status_code == 200
    assert u.get_json()['total'] == 50
    assert c.get('/api/consensus/RELIANCE').status_code == 200
    assert c.get('/api/consensus/RELIANCE/2H').status_code == 200
    assert c.get('/api/consensus/history/RELIANCE').status_code == 200
    assert c.get('/api/consensus/performance').status_code == 200
    assert c.get('/api/consensus/source-reliability').status_code == 200
    mh = c.get('/api/consensus/model-health')
    assert mh.status_code == 200
    assert mh.get_json()['auto_execute'] is False
