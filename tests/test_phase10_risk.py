"""Automated tests for Phase 10 Intelligent Risk Management & Portfolio Optimization."""
from app import create_app
from quant.risk.approval_engine import evaluate_trade_approval
from quant.risk.portfolio_guard import evaluate_portfolio_and_daily_guard
from quant.risk.position_sizing import calculate_intelligent_position_size
from quant.risk.profile import RiskProfile


def test_position_sizing_whole_shares_and_limits():
    prof = RiskProfile(total_capital=20000.0, max_risk_per_trade_pct=1.0, max_stock_exposure_pct=25.0)
    # Risk budget = ₹200; per share risk = ₹10 + ~₹1.47 cost => floor(200/11.47)=17; cap ₹5000 => floor(5000/1000)=5
    s = calculate_intelligent_position_size(1000.0, 990.0, 20000.0, prof)
    assert s['eligible'] is True
    assert s['quantity'] == 5
    assert s['position_value'] <= 5000.0

    # Min 1 share violates risk limit
    too_big = calculate_intelligent_position_size(5000.0, 4500.0, 20000.0, prof)
    assert too_big['eligible'] is False
    assert too_big['quantity'] == 0


def test_portfolio_and_daily_loss_guard():
    prof = RiskProfile(total_capital=20000.0, max_daily_loss_pct=3.0, max_open_positions=2, max_consecutive_losses=3)
    ok = evaluate_portfolio_and_daily_guard([{'symbol': 'TCS.NS', 'sector': 'IT', 'value': 4000, 'side': 'LONG'}], prof, daily_realized_pnl=100.0)
    assert ok['risk_restricted'] is False
    assert ok['total_exposure_rs'] == 4000.0

    hit = evaluate_portfolio_and_daily_guard([], prof, daily_realized_pnl=-700.0)
    assert hit['risk_restricted'] is True
    assert any('DAILY_LOSS_LIMIT_HIT' in r for r in hit['restrictions'])

    consec = evaluate_portfolio_and_daily_guard([], prof, consecutive_losses=3)
    assert consec['risk_restricted'] is True


def test_trade_approval_never_overrides_risk_rejection():
    prof = RiskProfile(total_capital=20000.0, max_daily_loss_pct=3.0, min_risk_reward_ratio=1.5)
    # High AI quality CANNOT override daily loss restriction
    rej = evaluate_trade_approval(
        'TCS.NS', 'IT', 1000.0, 990.0, 1030.0, prof,
        ai_quality_status='HIGH_QUALITY', multi_factor_confirmed=True, regime='BULLISH_TREND',
        daily_net_pnl=-800.0,
    )
    assert rej['decision'] == 'REJECTED'

    # Stale data rejected
    stale = evaluate_trade_approval('TCS.NS', 'IT', 1000.0, 990.0, 1030.0, prof, data_quality_status='STALE')
    assert stale['decision'] == 'REJECTED'

    # Clean trade approved
    ok = evaluate_trade_approval(
        'TCS.NS', 'IT', 1000.0, 990.0, 1030.0, prof,
        ai_quality_status='HIGH_QUALITY', multi_factor_confirmed=True, regime='BULLISH_TREND',
    )
    assert ok['decision'] == 'APPROVED'

    # Weak R:R rejected
    bad_rr = evaluate_trade_approval('TCS.NS', 'IT', 1000.0, 990.0, 1005.0, prof, ai_quality_status='HIGH_QUALITY', multi_factor_confirmed=True, regime='BULLISH_TREND')
    assert bad_rr['decision'] == 'REJECTED'


def test_phase10_api_and_routes_regression():
    client = create_app().test_client()
    res = client.post('/api/platform/risk-plan', json={
        'symbol': 'TCS.NS', 'sector': 'IT', 'entry_price': 1000, 'stop_loss': 990, 'target_price': 1030,
        'profile': {'total_capital': 20000, 'max_risk_per_trade_pct': 1.0, 'max_daily_loss_pct': 3.0},
    })
    assert res.status_code == 200
    data = res.get_json()
    assert data['success'] is True
    assert data['sizing']['quantity'] == 5
    for path in ('/', '/bot', '/ai-lab', '/market', '/risk', '/data-health', '/adaptive', '/signals', '/health'):
        assert client.get(path).status_code == 200
