"""
Final 10-Check Trade Approval Engine (Phase 10).
Decisions: APPROVED, APPROVED_WITH_CAUTION, REJECTED, WAIT_FOR_BETTER_ENTRY.
HARD RULE: High AI confidence NEVER overrides a risk-control rejection!
"""
import math
from typing import Any

from quant.models.config import IntradayCostConfig
from quant.risk.portfolio_guard import evaluate_portfolio_and_daily_guard
from quant.risk.position_sizing import calculate_intelligent_position_size
from quant.risk.profile import RiskProfile


def evaluate_trade_approval(
    symbol: str,
    sector: str,
    entry_price: float,
    stop_loss: float,
    target_price: float,
    profile: RiskProfile | None = None,
    ai_quality_status: str = 'INSUFFICIENT_DATA',
    multi_factor_confirmed: bool = False,
    regime: str = 'UNCERTAIN',
    data_quality_status: str = 'VALID',
    open_positions: list[dict[str, Any]] | None = None,
    daily_net_pnl: float = 0.0,
    trades_today: int = 0,
    consecutive_losses: int = 0,
    cost_config: IntradayCostConfig | None = None,
) -> dict[str, Any]:
    prof = profile or RiskProfile()
    cc = cost_config or IntradayCostConfig()
    rt_cost_pct = cc.round_trip_cost_pct()
    positions = open_positions or []

    checks: dict[str, dict[str, Any]] = {}
    hard_rejects: list[str] = []
    cautions: list[str] = []

    # 1. Data quality
    dq_ok = data_quality_status in ('VALID', 'OK', 'DELAYED')
    checks['data_quality'] = {'passed': dq_ok, 'value': data_quality_status}
    if not dq_ok:
        hard_rejects.append(f'Stale or invalid market data ({data_quality_status})')

    # 2. Entry & Stop-loss validity (incl. direction for side)
    side = 'LONG' if target_price >= entry_price else 'SHORT'
    prices_finite = math.isfinite(entry_price) and math.isfinite(stop_loss) and math.isfinite(target_price)
    sl_dir_ok = (stop_loss < entry_price) if side == 'LONG' else (stop_loss > entry_price)
    sl_ok = (
        prices_finite
        and entry_price > 0
        and stop_loss > 0
        and target_price > 0
        and sl_dir_ok
        and abs(entry_price - stop_loss) >= 0.05
    )
    checks['stop_loss_available'] = {'passed': sl_ok}
    if not sl_ok:
        hard_rejects.append('Valid entry, stop-loss (correct direction for side), and target levels required')

    # 3. Portfolio & daily risk guard
    guard = evaluate_portfolio_and_daily_guard(
        open_positions=positions,
        profile=prof,
        daily_realized_pnl=daily_net_pnl,
        trades_today=trades_today,
        consecutive_losses=consecutive_losses,
    )
    checks['daily_risk_limits'] = {'passed': not guard['risk_restricted'], 'restrictions': guard['restrictions']}
    if guard['risk_restricted']:
        hard_rejects.extend(guard['restrictions'])

    # 4. Position sizing (needed before sector cap check so proposed notional is included)
    cur_sec_exp = guard['sector_exposure_rs'].get(sector, 0.0)
    cur_sym_exp = guard['stock_exposure_rs'].get(symbol, 0.0)
    available_cap = max(0.0, prof.total_capital - guard['total_exposure_rs'])
    sizing = calculate_intelligent_position_size(
        entry_price=entry_price,
        stop_loss=stop_loss,
        available_capital=available_cap,
        profile=prof,
        existing_portfolio_exposure=guard['total_exposure_rs'],
        existing_stock_exposure=cur_sym_exp,
        cost_config=cc,
    )
    checks['position_sizing'] = {'passed': sizing['eligible'], 'quantity': sizing['quantity']}
    if not sizing['eligible']:
        hard_rejects.append(sizing['reason'])

    # 5. Sector exposure cap (includes proposed trade notional)
    max_sec_rs = prof.total_capital * (prof.max_sector_exposure_pct / 100.0)
    proposed_notional = max(0, sizing['quantity']) * max(0.0, entry_price if math.isfinite(entry_price) else 0.0)
    projected_sec_exp = cur_sec_exp + proposed_notional
    sec_ok = (cur_sec_exp < max_sec_rs) and (projected_sec_exp <= max_sec_rs)
    checks['sector_exposure'] = {
        'passed': sec_ok,
        'current_rs': cur_sec_exp,
        'proposed_notional_rs': round(proposed_notional, 2),
        'projected_rs': round(projected_sec_exp, 2),
        'limit_rs': round(max_sec_rs, 2),
    }
    if not sec_ok:
        hard_rejects.append(f'Sector {sector} exposure limit reached (₹{projected_sec_exp:,.0f}/₹{max_sec_rs:,.0f})')

    # 6. Risk-to-reward & net profitability after costs
    qty = sizing['quantity']
    gross_risk = abs(entry_price - stop_loss) * max(qty, 1)
    gross_reward = abs(target_price - entry_price) * max(qty, 1)
    est_costs = (entry_price * max(qty, 1)) * rt_cost_pct
    net_risk = gross_risk + est_costs
    net_reward = gross_reward - est_costs
    rr = (net_reward / net_risk) if net_risk > 0 else 0.0

    net_pos = net_reward > 0
    rr_ok = rr >= prof.min_risk_reward_ratio
    checks['net_profitability_after_costs'] = {'passed': net_pos, 'net_reward_rs': round(net_reward, 2)}
    checks['risk_reward'] = {'passed': rr_ok, 'ratio': round(rr, 2), 'min_required': prof.min_risk_reward_ratio}
    if not net_pos:
        hard_rejects.append('Expected reward does not cover NSE intraday brokerage, taxes & slippage')
    elif not rr_ok:
        hard_rejects.append(f'Net R:R {rr:.2f}:1 below minimum {prof.min_risk_reward_ratio:.2f}:1')

    # 7. Prediction quality & multi-factor confirmation & regime suitability
    checks['prediction_quality'] = {'passed': ai_quality_status in ('HIGH_QUALITY', 'MODERATE_QUALITY'), 'value': ai_quality_status}
    checks['multi_factor_confirmation'] = {'passed': bool(multi_factor_confirmed)}
    checks['market_regime'] = {'passed': regime not in ('HIGH_VOLATILITY', 'UNCERTAIN'), 'value': regime}

    if ai_quality_status in ('INSUFFICIENT_DATA', 'NO_TRADE'):
        cautions.append(f'AI quality gate is {ai_quality_status}')
    if not multi_factor_confirmed:
        cautions.append('Multi-factor confirmation pending')
    if regime in ('HIGH_VOLATILITY', 'UNCERTAIN', 'TRANSITION'):
        cautions.append(f'Market regime is {regime}')

    # Final decision — risk rejections can NEVER be overridden!
    if hard_rejects:
        decision = 'REJECTED'
    elif ai_quality_status == 'LOW_QUALITY' and not multi_factor_confirmed:
        decision = 'WAIT_FOR_BETTER_ENTRY'
    elif cautions:
        decision = 'APPROVED_WITH_CAUTION'
    else:
        decision = 'APPROVED'

    return {
        'symbol': symbol,
        'sector': sector,
        'side': side,
        'decision': decision,
        'reasons': hard_rejects if hard_rejects else (cautions if cautions else ['Passed all 10 risk and quality checks']),
        'sizing': sizing,
        'net_risk_rs': round(net_risk, 2),
        'net_reward_rs': round(net_reward, 2),
        'estimated_costs_rs': round(est_costs, 2),
        'risk_reward_ratio': round(rr, 2),
        'portfolio_guard': guard,
        'checks': checks,
        'hypothetical': True,
    }
