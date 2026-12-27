"""Tests for Alpha <-> Quantitative Brain Bridge (Phases 4-12 -> Alpha /bot)."""
from app import create_app
from app.services.alpha_brain_bridge import evaluate_brain_candidates
from quant.risk.profile import RiskProfile


def test_brain_bridge_respects_no_trade():
    res = evaluate_brain_candidates(
        rows=[
            {'symbol': 'TCS.NS', 'sector': 'IT', 'reference_price': 3500.0, 'decision_status': 'NO_TRADE'},
            {'symbol': 'INFY.NS', 'sector': 'IT', 'reference_price': 1500.0, 'decision_status': 'NO_TRADE'},
        ],
        regime='TRANSITION',
        trading_days=5,
        health_status='INSUFFICIENT_DATA',
    )
    assert res['connected'] is True
    assert res['paper_only'] is True
    assert res['approved_count'] == 0
    assert res['no_trade_count'] == 2


def test_brain_bridge_approves_valid_candidate_and_blocks_on_daily_loss():
    good_row = {
        'symbol': 'TCS.NS', 'sector': 'IT', 'reference_price': 1000.0,
        'decision_status': 'UP_CANDIDATE', 'q10_return': -0.005, 'q50_return': 0.015, 'q90_return': 0.025,
        'quality_score': 82.0, 'agreement_score': 0.85,
    }
    prof = RiskProfile(total_capital=20000.0, max_risk_per_trade_pct=1.0, max_daily_loss_pct=3.0, min_risk_reward_ratio=1.2)
    ok = evaluate_brain_candidates([good_row], regime='BULLISH_TREND', trading_days=60, health_status='HEALTHY', profile=prof)
    assert ok['approved_count'] == 1
    assert ok['approved_candidates'][0]['quantity'] >= 1
    assert ok['approved_candidates'][0]['paper_only'] is True

    # Daily loss hit MUST block even a HIGH_QUALITY Brain candidate!
    blocked = evaluate_brain_candidates([good_row], regime='BULLISH_TREND', trading_days=60, health_status='HEALTHY', profile=prof, daily_net_pnl=-800.0)
    assert blocked['approved_count'] == 0
    assert blocked['rejected_count'] == 1


def test_alpha_brain_api_endpoints():
    client = create_app().test_client()
    r1 = client.get('/api/bot/brain-status?horizon=1h')
    assert r1.status_code == 200
    assert r1.get_json()['success'] is True
    assert r1.get_json()['paper_only'] is True

    r2 = client.post('/api/bot/brain-trade-cycle', json={'horizon': '1h'})
    assert r2.status_code == 200
    assert r2.get_json()['paper_only'] is True
