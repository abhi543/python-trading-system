"""Unit & integration tests for Phase 23 Market Microstructure & Liquidity."""
import pandas as pd

from app import create_app
from quant.microstructure.analyzer import (
    classify_liquidity,
    compute_order_book_imbalance,
    compute_volume_profile,
    estimate_pressure_proxy,
    evaluate_entry_quality,
)
from quant.microstructure.capabilities import assess_provider_capabilities


def test_yahoo_capabilities_honestly_mark_l1_l2_unavailable():
    caps = assess_provider_capabilities('YAHOO_FINANCE')
    assert caps['level_1_quotes']['status'] == 'UNAVAILABLE'
    assert caps['level_2_order_book']['status'] == 'UNAVAILABLE'
    assert caps['trade_level_ticks']['status'] == 'UNAVAILABLE'
    assert caps['buy_sell_pressure']['status'] == 'PROXY_OHLCV'


def test_order_book_imbalance_real_vs_missing():
    miss = compute_order_book_imbalance(None, None)
    assert miss['status'] == 'UNAVAILABLE'
    assert miss['imbalance'] is None

    ob = compute_order_book_imbalance([600, 400], [300, 200])
    assert ob['status'] == 'MEASURED_L2'
    assert abs(ob['imbalance'] - (500.0 / 1500.0)) < 1e-3


def test_liquidity_profile_pressure_and_entry_quality():
    liq_hi = classify_liquidity(avg_traded_value_inr=80_000_000, rvol=1.4, order_value_inr=5000)
    assert liq_hi['classification'] == 'HIGH_LIQUIDITY'

    liq_miss = classify_liquidity(avg_traded_value_inr=None)
    assert liq_miss['classification'] == 'INSUFFICIENT_DATA'

    df = pd.DataFrame({
        'high': [101, 102, 103, 102, 104, 105],
        'low': [99, 100, 101, 100, 102, 103],
        'close': [100.5, 101.8, 102.5, 101.0, 103.5, 104.5],
        'volume': [1000, 1500, 2000, 1200, 1800, 2500],
    })
    vp = compute_volume_profile(df, bins=6)
    assert vp['status'] == 'PROXY_OHLCV'
    assert vp['val'] <= vp['poc'] <= vp['vah']

    pr = estimate_pressure_proxy(df)
    assert pr['status'] == 'PROXY_OHLCV'
    assert abs((pr['buy_pressure_pct'] + pr['sell_pressure_pct']) - 100.0) < 0.2

    eq = evaluate_entry_quality(liquidity=liq_hi, vwap_dist_pct=0.3, rvol=1.4)
    assert eq['outcome'] == 'HIGH_QUALITY'
    assert eq['risk_engine_override'] is False


def test_phase23_api_routes_and_dashboard():
    app = create_app()
    c = app.test_client()
    assert c.get('/microstructure').status_code == 200
    assert c.get('/api/microstructure/v2/capabilities').status_code == 200
    ov = c.get('/api/microstructure/v2/overview')
    assert ov.status_code == 200
    assert ov.get_json()['total_stocks'] == 50
    assert c.get('/api/microstructure/v2/RELIANCE').status_code == 200
    h = c.get('/api/microstructure/v2/health')
    assert h.status_code == 200
    assert h.get_json()['level_2_order_book'] == 'UNAVAILABLE'
