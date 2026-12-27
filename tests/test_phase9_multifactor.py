"""Automated tests for Phase 9 Multi-Factor Intelligence & Signal Generation Engine."""
import pytest

from app import create_app
from quant.multifactor.factors import score_factors
from quant.multifactor.levels import compute_analytical_levels
from quant.multifactor.lifecycle import transition_signal_state
from quant.multifactor.signal_engine import generate_unified_signal


def test_factor_scoring_handles_valid_and_missing():
    res = score_factors({'dist_ema_9': 0.008, 'rsi_14': 65.0, 'rvol_20': 1.8, 'ret_1': 0.003, 'close_location': 0.85, 'xs_ret_1_rank': 0.9, 'htf1h_rsi_14': 60.0, 'atr_pct_14': 0.005})
    assert res['scores']['trend'] > 0
    assert res['scores']['momentum'] > 0
    assert res['missing_factors'] == []

    empty = score_factors({})
    assert len(empty['missing_factors']) >= 5


def test_unified_signal_classifications_and_conflicts():
    low_data = generate_unified_signal({'trend': 0.8}, 0.7, 0.1, 0.2, 0.005, trading_days_history=5)
    assert low_data['signal'] == 'INSUFFICIENT_DATA'

    strong_buy = generate_unified_signal(
        {'trend': 0.9, 'momentum': 0.8, 'volume': 0.7, 'relative_strength': 0.8, 'mtf_alignment': 0.7},
        0.75, 0.10, 0.15, 0.006, trading_days_history=45, health_status='HEALTHY',
    )
    assert strong_buy['signal'] == 'STRONG_BUY_CANDIDATE'
    assert 'trend' in strong_buy['supporting_factors']

    no_edge = generate_unified_signal({'trend': 0.9}, 0.7, 0.1, 0.2, -0.001, trading_days_history=45, health_status='HEALTHY')
    assert no_edge['signal'] == 'NO_TRADE'


def test_analytical_levels_bull_and_bear():
    bull = compute_analytical_levels(1000.0, 'UP', atr_pct=0.006, q10_return=-0.005, q50_return=0.008, q90_return=0.016)
    assert bull['invalidation_stop'] < 1000.0 < bull['target_1'] <= bull['target_2']
    assert bull['analytical_only'] is True

    bear = compute_analytical_levels(1000.0, 'DOWN', atr_pct=0.006, q10_return=-0.016, q50_return=-0.008, q90_return=0.005)
    assert bear['invalidation_stop'] > 1000.0 > bear['target_1'] >= bear['target_2']
    with pytest.raises(ValueError):
        compute_analytical_levels(0.0, 'UP')


def test_signal_lifecycle_transitions():
    assert transition_signal_state('DETECTED', 'AWAITING_CONFIRMATION')['current'] == 'AWAITING_CONFIRMATION'
    assert transition_signal_state('AWAITING_CONFIRMATION', 'CONFIRMED')['is_terminal'] is False
    assert transition_signal_state('CONFIRMED', 'INVALIDATED')['is_terminal'] is True
    with pytest.raises(ValueError):
        transition_signal_state('CLOSED', 'DETECTED')


def test_phase9_routes_and_regression():
    client = create_app().test_client()
    for path in ('/', '/bot', '/ai-lab', '/market', '/risk', '/data-health', '/adaptive', '/signals', '/health'):
        assert client.get(path).status_code == 200, f'Failed {path}'
