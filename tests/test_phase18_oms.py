"""Unit & integration tests for Phase 18 Intelligent Trade Execution Engine (OMS)."""
from app import create_app
from quant.oms.cost_model import compute_execution_costs
from quant.oms.oms import CentralizedOMS
from quant.oms.order_types import compute_slippage, select_order_type
from quant.oms.reconciliation import reconcile_internal_vs_broker


def test_oms_requires_risk_auth_and_blocks_live():
    oms = CentralizedOMS('PAPER_SHADOW')
    no_auth = oms.create_and_submit(
        idempotency_key='k1', symbol='RELIANCE.NS', side='BUY', qty=5, reference_price=1300.0,
        risk_authorization_token=None, risk_approved_qty=5,
    )
    assert no_auth['state'] == 'REJECTED'

    over_qty = oms.create_and_submit(
        idempotency_key='k2', symbol='RELIANCE.NS', side='BUY', qty=10, reference_price=1300.0,
        risk_authorization_token='auth-1', risk_approved_qty=5,
    )
    assert over_qty['state'] == 'REJECTED'

    live = oms.create_and_submit(
        idempotency_key='k3', symbol='RELIANCE.NS', side='BUY', qty=5, reference_price=1300.0,
        risk_authorization_token='auth-1', risk_approved_qty=5, account_mode='LIVE',
    )
    assert live['state'] == 'REJECTED'


def test_oms_idempotency_timeout_and_partial_fills():
    oms = CentralizedOMS('PAPER_SHADOW')
    o1 = oms.create_and_submit(
        idempotency_key='idem-1', symbol='TCS.NS', side='BUY', qty=10, reference_price=3500.0,
        risk_authorization_token='auth-ok', risk_approved_qty=10,
    )
    dup = oms.create_and_submit(
        idempotency_key='idem-1', symbol='TCS.NS', side='BUY', qty=10, reference_price=3500.0,
        risk_authorization_token='auth-ok', risk_approved_qty=10,
    )
    assert dup['duplicate_blocked'] is True
    assert dup['internal_order_id'] == o1['internal_order_id']

    oms.record_fill(o1['internal_order_id'], fill_qty=4, fill_price=3501.0)
    assert o1['state'] == 'PARTIALLY_FILLED'
    assert o1['remaining_qty'] == 6
    oms.record_fill(o1['internal_order_id'], fill_qty=6, fill_price=3502.0)
    assert o1['state'] == 'FILLED'
    assert o1['avg_fill_price'] == 3501.6

    to = oms.create_and_submit(
        idempotency_key='timeout-1', symbol='INFY.NS', side='BUY', qty=5, reference_price=1500.0,
        risk_authorization_token='auth-ok', risk_approved_qty=5, simulate_timeout=True,
    )
    assert to['state'] == 'RECONCILIATION_REQUIRED'


def test_order_type_slippage_costs_and_reconcile():
    sel = select_order_type(spread_pct=None, qty=5)
    assert sel['order_type'] == 'LIMIT'
    sl_adv = compute_slippage(side='BUY', reference_price=100.0, avg_fill_price=100.5, qty=10)
    assert sl_adv['adverse_slippage_inr'] == 5.0
    assert sl_adv['price_improvement_inr'] == 0.0
    sl_imp = compute_slippage(side='BUY', reference_price=100.0, avg_fill_price=99.8, qty=10)
    assert sl_imp['adverse_slippage_inr'] == 0.0
    assert sl_imp['price_improvement_inr'] == 2.0

    cost = compute_execution_costs(entry_price=1000.0, exit_price=1010.0, qty=10, side='BUY', adverse_slippage_inr=1.0)
    assert cost['gross_pnl_inr'] == 100.0
    assert cost['net_pnl_inr'] < cost['gross_pnl_inr']

    rec = reconcile_internal_vs_broker(
        [{'broker_order_id': 'B1', 'symbol': 'X', 'filled_qty': 4, 'state': 'OPEN'}],
        [{'broker_order_id': 'B1', 'symbol': 'X', 'filled_qty': 6, 'state': 'OPEN'}, {'broker_order_id': 'B2', 'symbol': 'Y'}],
    )
    assert rec['status'] == 'DISCREPANCY_DETECTED'
    assert rec['discrepancy_count'] == 2
    assert rec['auto_corrective_orders_submitted'] is False


def test_phase18_api_routes_and_dashboard():
    app = create_app()
    c = app.test_client()
    assert c.get('/execution-desk').status_code == 200
    assert c.get('/api/execution/v2/health').status_code == 200
    assert c.get('/api/execution/v2/orders').status_code == 200
    assert c.get('/api/execution/v2/reconcile').status_code == 200
    sub = c.post('/api/execution/v2/submit', json={
        'idempotency_key': 'api-test-1', 'symbol': 'RELIANCE.NS', 'side': 'BUY',
        'qty': 2, 'reference_price': 1300.0, 'risk_authorization_token': 'auth-demo', 'risk_approved_qty': 2,
    })
    assert sub.status_code == 200
    assert sub.get_json()['order']['state'] == 'OPEN'
    h = c.post('/api/execution/v2/halt', json={'halted': False})
    assert h.status_code == 200
    assert h.get_json()['blind_liquidation'] is False
