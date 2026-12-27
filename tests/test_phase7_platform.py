"""Phase 7 unified platform tests: financial risk math, new routes, APIs & regressions."""
import pytest
from app import create_app
from quant.risk.position_risk import calculate_position_risk


def test_position_risk_calculator_long_and_warnings():
    r = calculate_position_risk(entry_price=1000.0, quantity=5, stop_loss=990.0, target_price=1020.0, capital=20000.0)
    assert r['side'] == 'LONG'
    assert r['position_value'] == 5000.0
    assert r['capital_allocation_pct'] == 25.0
    assert r['gross_risk'] == 50.0
    assert r['gross_reward'] == 100.0
    assert r['estimated_costs'] > 0
    assert r['net_risk'] > r['gross_risk']
    assert r['net_reward'] < r['gross_reward']
    assert r['risk_reward_ratio'] > 1.0
    assert r['hypothetical'] is True


def test_position_risk_calculator_short_and_validation():
    s = calculate_position_risk(entry_price=1000.0, quantity=10, stop_loss=1010.0, target_price=995.0, capital=15000.0)
    assert s['side'] == 'SHORT'
    assert s['gross_risk'] == 100.0
    assert s['gross_reward'] == 50.0
    assert any('concentration' in w.lower() for w in s['warnings'])
    with pytest.raises(ValueError):
        calculate_position_risk(0, 5, 990, 1020, 20000)


def test_phase7_routes_and_regression():
    client = create_app().test_client()
    for path in ('/', '/bot', '/ai-lab', '/market', '/risk', '/data-health', '/health'):
        assert client.get(path).status_code == 200, f'Failed {path}'

    rk = client.post('/api/platform/risk-calc', json={
        'entry_price': 1000, 'quantity': 5, 'stop_loss': 990, 'target_price': 1020, 'capital': 20000,
    })
    assert rk.status_code == 200
    assert rk.get_json()['success'] is True
    assert client.post('/api/platform/risk-calc', json={'entry_price': -1}).status_code == 400
