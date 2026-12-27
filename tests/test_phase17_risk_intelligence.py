"""Unit & integration tests for Phase 17 Advanced Risk Intelligence Engine."""
from concurrent.futures import ThreadPoolExecutor

from app import create_app
from quant.risk_intelligence.dynamic_risk import evaluate_dynamic_risk_adjustment
from quant.risk_intelligence.engine import AdvancedRiskEngine
from quant.risk_intelligence.portfolio import compute_portfolio_risk_snapshot
from quant.risk_intelligence.sizing import evaluate_trade_sizing_and_stop
from quant.risk_intelligence.stress_test import run_portfolio_stress_tests


def test_portfolio_snapshot_exposure_and_alerts():
    pos = [
        {'symbol': 'RELIANCE.NS', 'side': 'LONG', 'qty': 25, 'entry_price': 1300.0, 'current_price': 1290.0, 'stop_loss': 1280.0, 'sector': 'Energy'},
    ]
    snap = compute_portfolio_risk_snapshot(positions=pos, pending_orders=[{'qty': 5, 'price': 1300.0}], realized_pnl_today=-250.0)
    assert snap['gross_exposure_inr'] == 32250.0
    assert snap['pending_order_exposure_inr'] == 6500.0
    assert 'SOFT_DAILY_LOSS_ALERT' in snap['alerts']


def test_dynamic_risk_never_increases_hard_limits():
    r1 = evaluate_dynamic_risk_adjustment(volatility_state='HIGH_VOLATILITY', regime_label='TRANSITION')
    assert 0.0 < r1['size_multiplier'] <= 0.5
    assert r1['can_increase_hard_limits'] is False

    r2 = evaluate_dynamic_risk_adjustment(drawdown_pct=2.5)
    assert r2['action'] == 'TEMPORARILY_BLOCKED'
    assert r2['size_multiplier'] == 0.0

    r3 = evaluate_dynamic_risk_adjustment(broker_inconsistent=True)
    assert r3['action'] == 'MANUAL_REVIEW_REQUIRED'
    assert r3['size_multiplier'] == 0.0


def test_sizing_validates_stop_direction_and_tick():
    bad_dir = evaluate_trade_sizing_and_stop(
        symbol='TCS.NS', side='BUY', entry_price=3500.0, stop_loss=3520.0, target_price=3560.0,
        requested_qty=2, available_capital_inr=20000.0, remaining_daily_loss_inr=600.0,
    )
    assert bad_dir['valid'] is False

    bad_tick = evaluate_trade_sizing_and_stop(
        symbol='TCS.NS', side='BUY', entry_price=3500.0, stop_loss=3480.03, target_price=3560.0,
        requested_qty=2, available_capital_inr=20000.0, remaining_daily_loss_inr=600.0,
    )
    assert bad_tick['valid'] is False

    ok = evaluate_trade_sizing_and_stop(
        symbol='RELIANCE.NS', side='BUY', entry_price=1300.0, stop_loss=1290.0, target_price=1330.0,
        requested_qty=5, available_capital_inr=20000.0, remaining_daily_loss_inr=600.0,
    )
    assert ok['valid'] is True
    assert ok['approved_qty'] == 5


def test_atomic_idempotency_and_concurrency():
    eng = AdvancedRiskEngine(enforcement_mode='SHADOW')
    r1 = eng.evaluate_proposal(
        proposal_id='p-same', symbol='RELIANCE.NS', side='BUY',
        entry_price=1300.0, stop_loss=1290.0, target_price=1330.0, requested_qty=5,
    )
    r2 = eng.evaluate_proposal(
        proposal_id='p-same', symbol='RELIANCE.NS', side='BUY',
        entry_price=1300.0, stop_loss=1290.0, target_price=1330.0, requested_qty=5,
    )
    assert r2['idempotent_replay'] is True
    assert r1['authorization_token'] == r2['authorization_token']

    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = [
            ex.submit(
                eng.evaluate_proposal, proposal_id=f'c-{i}', symbol='TCS.NS', side='BUY',
                entry_price=3500.0, stop_loss=3480.0, target_price=3560.0, requested_qty=2,
            )
            for i in range(4)
        ]
        results = [f.result() for f in futs]
    assert all(r['enforcement_mode'] == 'SHADOW' for r in results)
    assert len(eng.get_audit_log(limit=20)) == 5


def test_stress_tests_labeled_synthetic():
    snap = compute_portfolio_risk_snapshot(positions=[
        {'symbol': 'INFY.NS', 'side': 'LONG', 'qty': 10, 'entry_price': 1500.0, 'current_price': 1500.0}
    ])
    st = run_portfolio_stress_tests(snap)
    assert st['simulation_type'] == 'SYNTHETIC_SIMULATION'
    assert len(st['scenarios']) == 8


def test_phase17_api_routes_and_dashboard():
    app = create_app()
    c = app.test_client()
    assert c.get('/risk-center').status_code == 200
    assert c.get('/api/risk/v2/portfolio').status_code == 200
    assert c.get('/api/risk/v2/stress-test').status_code == 200
    assert c.get('/api/risk/v2/health').status_code == 200
    assert c.get('/api/risk/v2/audit-log').status_code == 200
    ev = c.post('/api/risk/v2/evaluate', json={
        'symbol': 'RELIANCE.NS', 'side': 'BUY',
        'entry_price': 1300.0, 'stop_loss': 1290.0, 'target_price': 1330.0, 'requested_qty': 5,
    })
    assert ev.status_code == 200
    assert ev.get_json()['decision']['enforcement_mode'] == 'SHADOW'
