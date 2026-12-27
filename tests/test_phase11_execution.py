"""Automated tests for Phase 11 Advanced Trade Execution Intelligence & Optimization."""
from app import create_app
from quant.execution.entry_timing import evaluate_entry_timing
from quant.execution.execution_plan import build_execution_plan
from quant.execution.execution_score import compute_execution_quality_score
from quant.execution.liquidity_slippage import assess_liquidity, estimate_slippage
from quant.execution.strategies import build_staggered_slices, simulate_limit_fill


def test_entry_timing_decisions_and_expiry():
    assert evaluate_entry_timing(1000.5, 1000.0, 990.0)['decision'] == 'ENTER_NOW'
    assert evaluate_entry_timing(1010.0, 1000.0, 990.0)['decision'] == 'WAIT_FOR_BETTER_ENTRY'
    assert evaluate_entry_timing(1000.5, 1000.0, 990.0, volume_confirmed=False)['decision'] == 'WAIT_FOR_CONFIRMATION'
    assert evaluate_entry_timing(1000.5, 1000.0, 990.0, elapsed_minutes=35, max_wait_minutes=30)['decision'] == 'ENTRY_MISSED'
    assert evaluate_entry_timing(989.0, 1000.0, 990.0)['decision'] == 'CANCEL_TRADE'
    assert evaluate_entry_timing(1000.0, 1000.0, 990.0, data_quality_status='STALE')['decision'] == 'CANCEL_TRADE'


def test_limit_fill_requires_penetration_and_staggered_never_exceeds():
    # Touching exact limit price MUST NOT fill!
    touch = simulate_limit_fill('BUY', 1000.0, 5, bar_low=1000.0, bar_high=1005.0, penetration_buffer_pct=0.0005)
    assert touch['status'] == 'UNFILLED'
    assert touch['filled_quantity'] == 0

    pen = simulate_limit_fill('BUY', 1000.0, 5, bar_low=999.0, bar_high=1005.0, penetration_buffer_pct=0.0005)
    assert pen['status'] == 'FILLED_SIMULATED'
    assert pen['filled_quantity'] == 5

    slices = build_staggered_slices(7, slices=3)
    assert sum(slices) == 7
    assert build_staggered_slices(0, slices=3) == []


def test_liquidity_slippage_and_execution_score():
    assert assess_liquidity(5, avg_bar_volume=None)['classification'] == 'INSUFFICIENT_DATA'
    assert assess_liquidity(10, avg_bar_volume=80000)['classification'] == 'HIGH_LIQUIDITY'
    assert assess_liquidity(5000, avg_bar_volume=8000)['classification'] == 'LOW_LIQUIDITY'

    sl = estimate_slippage(1000.0, 5, direction='LONG', bar_volume=50000, strategy='MARKET')
    assert sl['mode'] == 'SIMULATED'
    assert sl['estimated_exec_price'] > 1000.0

    sc = compute_execution_quality_score('ENTER_NOW', 'HIGH_LIQUIDITY', 0.03, 0.14)
    assert 0.0 <= sc['execution_score'] <= 100.0
    assert sc['execution_band'] in ('EXCELLENT', 'GOOD')


def test_execution_plan_api_and_routes():
    plan = build_execution_plan('TCS.NS', 'LONG', 1000.5, 1000.0, 990.0, approved_quantity=5, bar_volume=40000)
    assert plan['simulated'] is True
    assert plan['costs']['buy_side_rs'] > 0 and plan['costs']['sell_side_rs'] > 0
    assert len(plan['strategy_comparison']) == 4

    client = create_app().test_client()
    r = client.post('/api/platform/execution-plan', json={'symbol': 'TCS.NS', 'current_price': 1001, 'proposed_entry': 1000, 'stop_loss': 990, 'approved_quantity': 5})
    assert r.status_code == 200 and r.get_json()['simulated'] is True
    for path in ('/', '/bot', '/ai-lab', '/market', '/risk', '/data-health', '/adaptive', '/signals', '/execution', '/health'):
        assert client.get(path).status_code == 200
