"""Unit & integration tests for Phase 15 Adaptive Market Regime Intelligence Engine."""
import numpy as np
import pandas as pd

from app import create_app
from quant.regime.classifier import classify_multi_timeframe, classify_snapshot_regime
from quant.regime.strategy_compat import evaluate_strategy_compatibility
from quant.regime.transitions import detect_regime_transitions


def test_coexisting_bullish_and_high_volatility():
    row = {
        'close': 1020.0, 'ema_9': 1015.0, 'ema_20': 1005.0, 'ema_50': 990.0,
        'ret_5': 0.006, 'ret_20': 0.015, 'rsi_14': 68.0,
        'atr_pct_14': 0.0065, 'vol_std_5': 0.0060, 'vol_std_20': 0.0032,
        'breadth_pct_positive': 0.75,
    }
    res = classify_snapshot_regime(row, symbol='NIFTY_50', market_scope='MARKET')
    assert res['regime_label'] == 'STRONG_BULLISH'
    assert res['volatility_state'] == 'HIGH_VOLATILITY'
    assert 'STRONG_BULLISH' in res['coexisting_regimes']
    assert 'HIGH_VOLATILITY' in res['coexisting_regimes']
    assert res['volatility_dynamics'] == 'VOLATILITY_EXPANSION'


def test_conflicting_evidence_reduces_confidence():
    row = {
        'close': 999.0, 'ema_9': 1002.0, 'ema_20': 1000.0, 'ema_50': 1004.0,
        'ret_5': 0.003, 'ret_20': -0.006, 'rsi_14': 32.0,
    }
    res = classify_snapshot_regime(row, symbol='INFY.NS')
    assert len(res['conflicting_evidence']) >= 2
    assert res['confidence'] <= 0.50


def test_multi_timeframe_disagreement_detected():
    # First 70 bars falling, last 6 bars rising sharply -> 5m bullish vs 1h/daily bearish
    closes = list(np.linspace(1100, 1000, 72)) + list(np.linspace(1002, 1015, 6))
    df = pd.DataFrame({'close': closes})
    mtf = classify_multi_timeframe(df)
    assert mtf['alignment'] == 'CONFLICTED'
    assert mtf['timeframes']['5m']['direction'] == 'BULLISH'


def test_transition_hysteresis_blocks_single_candle_flicker():
    hist = [
        {'regime_label': 'SIDEWAYS', 'volatility_state': 'NORMAL_VOLATILITY', 'classification_timestamp': 't0', 'symbol': 'X'},
        {'regime_label': 'STRONG_BULLISH', 'volatility_state': 'NORMAL_VOLATILITY', 'classification_timestamp': 't1', 'symbol': 'X'},
        {'regime_label': 'SIDEWAYS', 'volatility_state': 'NORMAL_VOLATILITY', 'classification_timestamp': 't2', 'symbol': 'X'},
        {'regime_label': 'STRONG_BULLISH', 'volatility_state': 'NORMAL_VOLATILITY', 'classification_timestamp': 't3', 'symbol': 'X'},
        {'regime_label': 'STRONG_BULLISH', 'volatility_state': 'NORMAL_VOLATILITY', 'classification_timestamp': 't4', 'symbol': 'X'},
    ]
    events = detect_regime_transitions(hist, min_persistence_bars=2)
    assert len(events) == 1
    assert events[0]['from_state'] == 'SIDEWAYS'
    assert events[0]['to_state'] == 'STRONG_BULLISH'
    assert events[0]['timestamp_utc'] == 't4'


def test_strategy_compatibility_never_overrides_risk():
    compat = evaluate_strategy_compatibility({'regime_label': 'STRONG_BEARISH', 'volatility_state': 'HIGH_VOLATILITY', 'confidence': 0.72})
    assert compat['risk_engine_override'] is False
    assert compat['strategies']['TREND_FOLLOWING_LONG']['status'] == 'BLOCKED'
    assert compat['strategies']['TREND_FOLLOWING_SHORT']['status'] == 'ELIGIBLE'
    assert 'HIGH_VOLATILITY' in compat['volatility_guidance']


def test_phase15_api_routes_and_dashboard():
    app = create_app()
    c = app.test_client()
    assert c.get('/regime').status_code == 200
    assert c.get('/api/regime/current').status_code == 200
    ov = c.get('/api/regime/market-overview')
    assert ov.status_code == 200
    assert ov.get_json()['total_stocks'] == 50
    assert c.get('/api/regime/RELIANCE').status_code == 200
    assert c.get('/api/regime/history/RELIANCE').status_code == 200
    assert c.get('/api/regime/strategy-compatibility').status_code == 200
    mh = c.get('/api/regime/model-health')
    assert mh.status_code == 200
    assert mh.get_json()['auto_change_risk_limits'] is False
