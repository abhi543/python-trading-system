"""Comprehensive unit & integration tests for Phase 20 Position Management."""
from app import create_app
from quant.position_mgmt.engine import PositionManagementEngine


def test_breakeven_trailing_and_no_stop_widening():
    pm = PositionManagementEngine()
    # +1.6% -> move stop to breakeven + cost buffer
    be = pm.evaluate_position(
        position_id='pos-1', symbol='RELIANCE.NS', side='LONG',
        entry_price=1000.0, current_price=1016.0, remaining_qty=10,
        initial_stop_loss=990.0, current_stop_loss=990.0, target_price=1050.0,
    )
    assert be['decision'] == 'MOVE_STOP'
    assert be['proposed_stop_loss'] > 1000.0

    # +2.2% -> activate percentage-based trailing stop (1% below peak 1022)
    tr = pm.evaluate_position(
        position_id='pos-1', symbol='RELIANCE.NS', side='LONG',
        entry_price=1000.0, current_price=1022.0, remaining_qty=10,
        initial_stop_loss=990.0, current_stop_loss=1001.20, target_price=1050.0,
        highest_price=1022.0,
    )
    assert tr['decision'] == 'ACTIVATE_TRAILING_STOP'
    assert tr['proposed_stop_loss'] >= 1011.0


def test_partial_exit_is_idempotent_per_milestone():
    pm = PositionManagementEngine()
    p1 = pm.evaluate_position(
        position_id='pos-2', symbol='TCS.NS', side='LONG',
        entry_price=1000.0, current_price=1030.0, remaining_qty=10,
        initial_stop_loss=990.0, current_stop_loss=990.0, target_price=1080.0,
    )
    assert p1['decision'] == 'PARTIAL_EXIT'
    assert p1['proposed_qty'] == 5

    # Repeating same milestone must NOT trigger another PARTIAL_EXIT
    p2 = pm.evaluate_position(
        position_id='pos-2', symbol='TCS.NS', side='LONG',
        entry_price=1000.0, current_price=1030.0, remaining_qty=5,
        initial_stop_loss=990.0, current_stop_loss=1001.20, target_price=1080.0,
    )
    assert p2['decision'] != 'PARTIAL_EXIT'


def test_exits_deterioration_and_safety_guards():
    pm = PositionManagementEngine()
    # Hard stop hit
    sl = pm.evaluate_position(
        position_id='p-sl', symbol='X', side='LONG',
        entry_price=1000.0, current_price=989.0, remaining_qty=5,
        initial_stop_loss=990.0, current_stop_loss=990.0, target_price=1030.0,
    )
    assert sl['decision'] == 'FULL_EXIT'

    # AI confidence drop in drawdown -> REDUCE
    ai = pm.evaluate_position(
        position_id='p-ai', symbol='X', side='LONG',
        entry_price=1000.0, current_price=996.0, remaining_qty=6,
        initial_stop_loss=990.0, current_stop_loss=990.0, target_price=1030.0,
        ai_confidence_drop=0.25,
    )
    assert ai['decision'] == 'REDUCE'

    # Stale data -> HOLD safely
    st = pm.evaluate_position(
        position_id='p-st', symbol='X', side='LONG',
        entry_price=1000.0, current_price=980.0, remaining_qty=5,
        initial_stop_loss=990.0, current_stop_loss=990.0, target_price=1030.0,
        data_age_minutes=30.0,
    )
    assert st['decision'] == 'HOLD'

    # Risk veto -> HOLD
    rv = pm.evaluate_position(
        position_id='p-rv', symbol='X', side='LONG',
        entry_price=1000.0, current_price=1025.0, remaining_qty=5,
        initial_stop_loss=990.0, current_stop_loss=990.0, target_price=1060.0,
        risk_veto=True,
    )
    assert rv['decision'] == 'HOLD'
    assert rv['risk_validation'] == 'VETOED'

    # Thesis reversed -> FULL_EXIT
    tr = pm.evaluate_position(
        position_id='p-tr', symbol='X', side='LONG',
        entry_price=1000.0, current_price=1005.0, remaining_qty=5,
        initial_stop_loss=990.0, current_stop_loss=990.0, target_price=1040.0,
        thesis_reversed=True,
    )
    assert tr['decision'] == 'FULL_EXIT'

    # Kill switch pauses actions without blind liquidation
    pm.set_kill_switch(True)
    ks = pm.evaluate_position(
        position_id='p-ks', symbol='X', side='LONG',
        entry_price=1000.0, current_price=980.0, remaining_qty=5,
        initial_stop_loss=990.0, current_stop_loss=990.0, target_price=1040.0,
    )
    assert ks['decision'] == 'HOLD'


def test_add_qty_requires_approval_and_api_works():
    pm = PositionManagementEngine()
    a1 = pm.evaluate_position(
        position_id='p-add', symbol='INFY.NS', side='LONG',
        entry_price=1000.0, current_price=1010.0, remaining_qty=4,
        initial_stop_loss=990.0, current_stop_loss=990.0, target_price=1040.0,
        regime_label='STRONG_BULLISH', add_qty_approved=True,
    )
    assert a1['decision'] == 'ADD_QUANTITY'

    app = create_app()
    c = app.test_client()
    assert c.get('/positions').status_code == 200
    assert c.get('/api/positions/v2/active').status_code == 200
    assert c.get('/api/positions/v2/history').status_code == 200
    assert c.get('/api/positions/v2/health').status_code == 200
    ev = c.post('/api/positions/v2/evaluate', json={
        'position_id': 'api-p1', 'symbol': 'RELIANCE.NS', 'side': 'LONG',
        'entry_price': 1300.0, 'current_price': 1322.0, 'remaining_qty': 4,
        'initial_stop_loss': 1290.0, 'current_stop_loss': 1290.0, 'target_price': 1360.0,
    })
    assert ev.status_code == 200
    assert ev.get_json()['decision']['decision'] == 'MOVE_STOP'
    ks = c.post('/api/positions/v2/kill-switch', json={'active': False})
    assert ks.status_code == 200
    assert ks.get_json()['blind_liquidation'] is False
