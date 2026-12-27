"""Unit & integration tests for Phase 19 Portfolio Optimization & Capital Allocation."""
from app import create_app
from quant.portfolio_opt.allocator import allocate_portfolio_capital
from quant.portfolio_opt.ranking import detect_horizon_conflicts, rank_consensus_opportunities
from quant.portfolio_opt.reservations import CapitalReservationLedger


def test_horizon_conflict_blocks_double_allocation():
    uni = {
        'AAA.NS': {
            '30M': {'decision': 'BUY_CANDIDATE', 'clears_cost': True, 'expected_net_move_pct': 0.25, 'trade_quality_score': 70, 'consensus_score': 0.45},
            '3H': {'decision': 'SELL_CANDIDATE', 'clears_cost': True, 'expected_net_move_pct': 0.30, 'trade_quality_score': 72, 'consensus_score': -0.50},
        },
        'BBB.NS': {
            '30M': {'decision': 'NO_TRADE', 'clears_cost': False, 'expected_net_move_pct': -0.05},
            '2H': {'decision': 'BUY_CANDIDATE', 'clears_cost': True, 'expected_net_move_pct': 0.28, 'trade_quality_score': 75, 'consensus_score': 0.42},
        },
    }
    conflicts = detect_horizon_conflicts(uni)
    assert len(conflicts) == 1
    assert conflicts[0]['symbol'] == 'AAA.NS'

    ranked = rank_consensus_opportunities(uni, horizon='2H', conflict_symbols={'AAA.NS'})
    assert len(ranked) == 1
    assert ranked[0]['symbol'] == 'BBB.NS'
    assert ranked[0]['rank'] == 1


def test_allocator_comfortable_with_no_allocation_and_caps():
    empty = allocate_portfolio_capital([])
    assert empty['status'] == 'NO_ALLOCATION'
    assert empty['allocated_capital_inr'] == 0.0
    assert empty['can_exceed_phase17_limits'] is False

    opps = [
        {'symbol': f'S{i}.NS', 'horizon': '2H', 'decision': 'BUY_CANDIDATE', 'status': 'ELIGIBLE', 'opportunity_score': 70 + i, 'expected_net_move_pct': 0.25}
        for i in range(6)
    ]
    res = allocate_portfolio_capital(opps, method='conservative_preservation')
    assert res['status'] == 'ALLOCATION_PROPOSED'
    assert len(res['allocations']) == 4  # capped by Phase 13 max_simultaneous_positions=4
    assert res['allocated_capital_inr'] <= 4000.0  # capped by Rs 1000 margin/trade rule
    assert res['unallocated_capital_inr'] >= 16000.0


def test_reservation_ledger_idempotency_and_limit():
    led = CapitalReservationLedger()
    r1 = led.reserve(proposal_id='p1', symbol='TCS.NS', amount_inr=1000.0, available_capital_inr=1500.0)
    assert r1['status'] == 'ACTIVE'
    dup = led.reserve(proposal_id='p1', symbol='TCS.NS', amount_inr=1000.0, available_capital_inr=1500.0)
    assert dup['duplicate_blocked'] is True
    over = led.reserve(proposal_id='p2', symbol='INFY.NS', amount_inr=1000.0, available_capital_inr=1500.0)
    assert over['status'] == 'REJECTED'
    led.release('p1')
    assert led.total_reserved_inr() == 0.0


def test_phase19_api_routes_and_dashboard():
    app = create_app()
    c = app.test_client()
    assert c.get('/portfolio').status_code == 200
    assert c.get('/api/portfolio/v2/overview?horizon=2H').status_code == 200
    assert c.get('/api/portfolio/v2/rankings?horizon=2H').status_code == 200
    assert c.get('/api/portfolio/v2/allocate?horizon=2H').status_code == 200
    assert c.get('/api/portfolio/v2/reservations').status_code == 200
    h = c.get('/api/portfolio/v2/health')
    assert h.status_code == 200
    assert h.get_json()['auto_allocate'] is False
    rv = c.post('/api/portfolio/v2/reserve', json={'proposal_id': 'api-r1', 'symbol': 'RELIANCE.NS', 'amount_inr': 1000.0})
    assert rv.status_code == 200
