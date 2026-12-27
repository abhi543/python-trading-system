"""Automated tests for Phase 13 Configuration Consolidation, Unified State & Hybrid Permission Gate."""
import pytest

from app import create_app
from app.services.permission_gate import HybridPermissionGate, ORDER_LIFECYCLE_STATES
from app.services.platform_config import PlatformConfigService
from app.services.trading_state import build_health_matrix, compute_system_state


def test_platform_config_single_source_and_validation():
    svc = PlatformConfigService()
    cfg = svc.get()
    assert cfg.starting_capital_inr == 20000.0
    assert cfg.margin_per_trade_inr == 1000.0
    assert cfg.max_simultaneous_positions == 4
    assert cfg.live_trading_enabled is False
    assert cfg.paper_trading_enabled is True

    # Non-human actor cannot modify risk limits
    with pytest.raises(PermissionError):
        svc.update({'max_daily_loss_pct': 9.0}, actor='AI_ENGINE')

    # Live trading blocked until verified broker adapter
    with pytest.raises(ValueError):
        svc.update({'live_trading_enabled': True}, actor='human_operator')

    # Safe update works and logs audit history
    updated = svc.update({'max_trades_per_day': 5}, actor='human_operator')
    assert updated.max_trades_per_day == 5
    assert len(svc.get_history()) == 2


def test_unified_state_and_honest_health_matrix():
    assert compute_system_state(False, True, False) == 'ERROR'
    assert compute_system_state(True, True, True) == 'RISK_HALTED'
    assert compute_system_state(True, True, False, live_broker_connected=False) == 'PAPER_TRADING'
    assert compute_system_state(True, False, False) == 'READY'

    m = build_health_matrix(db_connected=True, candles_count=100, models_count=3, brain_connected=True, brain_days=5)
    assert m['modules']['zerodha_auth']['status'] == 'NOT_CONNECTED'
    assert m['modules']['broker_connectivity']['status'] == 'DISABLED'
    assert m['modules']['execution_engine']['status'] == 'PAPER_ONLY'


def test_hybrid_permission_gate_and_idempotency():
    gate = HybridPermissionGate()
    assert len(ORDER_LIFECYCLE_STATES) == 13

    # AI / Strategy cannot bypass execution or modify risk
    assert gate.validate_execution_request('AI_ENGINE', 'k1', True, True)['allowed'] is False
    assert gate.validate_execution_request('STRATEGY_ENGINE', 'k2', True, True)['allowed'] is False
    assert gate.authorize_action('AI_ENGINE', 'MODIFY_RISK_LIMITS') is False

    # Fail-closed when Risk Engine unavailable or risk rejected
    assert gate.validate_execution_request('EXECUTION_ENGINE', 'k3', True, True, risk_engine_available=False)['allowed'] is False
    assert gate.validate_execution_request('EXECUTION_ENGINE', 'k4', True, False)['allowed'] is False
    assert gate.validate_execution_request('EXECUTION_ENGINE', 'k5', True, True, live_mode_requested=True, live_trading_enabled=False)['allowed'] is False

    # Valid paper submission passes once; duplicate idempotency key is rejected!
    assert gate.validate_execution_request('EXECUTION_ENGINE', 'dup-key', True, True)['allowed'] is True
    assert gate.validate_execution_request('EXECUTION_ENGINE', 'dup-key', True, True)['allowed'] is False

    # Emergency shutdown blocks all new submissions without blind liquidation
    with pytest.raises(PermissionError):
        gate.trigger_emergency_shutdown('AI_ENGINE')
    em = gate.trigger_emergency_shutdown('HUMAN_OPERATOR', 'Test halt')
    assert em['blind_liquidation'] is False
    assert gate.validate_execution_request('EXECUTION_ENGINE', 'k6', True, True)['allowed'] is False


def test_phase13_apis_and_regression():
    client = create_app().test_client()
    r1 = client.get('/api/platform/config')
    assert r1.status_code == 200
    assert r1.get_json()['config']['starting_capital_inr'] == 20000.0
    assert r1.get_json()['config']['live_trading_enabled'] is False

    r2 = client.get('/api/platform/state')
    assert r2.status_code == 200
    assert r2.get_json()['modules']['broker_connectivity']['status'] == 'DISABLED'
    assert client.get('/api/platform/health-matrix').status_code == 200
