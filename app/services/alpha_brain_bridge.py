"""
Alpha <-> Quantitative Brain Bridge (Phases 4-12 -> Alpha /bot).
Lets Alpha read validated Nifty 50 Brain signals directly from Neon PostgreSQL,
run every candidate through Phase 10 Risk Approval and Phase 11 Entry Timing,
and STRICTLY RESPECT NO_TRADE / INSUFFICIENT_DATA / REJECTED decisions.
Paper trading ONLY — zero live broker orders!
"""
import math
from typing import Any

from quant.execution.entry_timing import evaluate_entry_timing
from quant.multifactor.levels import compute_analytical_levels
from quant.risk.approval_engine import evaluate_trade_approval
from quant.risk.profile import RiskProfile


def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def evaluate_brain_candidates(
    rows: list[dict[str, Any]],
    regime: str = 'UNCERTAIN',
    trading_days: int = 0,
    health_status: str = 'INSUFFICIENT_DATA',
    profile: RiskProfile | None = None,
    daily_net_pnl: float = 0.0,
    trades_today: int = 0,
    consecutive_losses: int = 0,
    open_positions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Pure, unit-testable bridge evaluating Brain rows through Phase 10 Risk & Phase 11 Timing.
    Never forces trades when Brain says NO_TRADE or INSUFFICIENT_DATA.
    """
    prof = profile or RiskProfile(total_capital=20000.0, max_risk_per_trade_pct=1.0, max_daily_loss_pct=3.0)
    approved: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    no_trade_count = 0

    for r in rows:
        dec = str(r.get('decision_status', 'NO_TRADE')).upper()
        if dec not in ('UP_CANDIDATE', 'DOWN_CANDIDATE'):
            no_trade_count += 1
            continue

        sym = r.get('symbol')
        if not sym:
            no_trade_count += 1
            continue

        price = _safe_float(r.get('reference_price'), 0.0)
        q10 = _safe_float(r.get('q10_return'), -0.005)
        q50 = _safe_float(r.get('q50_return'), 0.0)
        q90 = _safe_float(r.get('q90_return'), 0.005)
        if not (math.isfinite(price) and price > 0 and math.isfinite(q10) and math.isfinite(q50) and math.isfinite(q90)):
            no_trade_count += 1
            continue

        direction = 'UP' if dec == 'UP_CANDIDATE' else 'DOWN'
        levels = compute_analytical_levels(
            price=price,
            direction=direction,
            q10_return=q10,
            q50_return=q50,
            q90_return=q90,
        )
        quality_score = _safe_float(r.get('quality_score'), 0.0)
        agreement_score = _safe_float(r.get('agreement_score'), 0.0)
        ai_quality = 'HIGH_QUALITY' if quality_score >= 75 else (
            'MODERATE_QUALITY' if quality_score >= 55 else 'LOW_QUALITY'
        )
        if trading_days < 20 or health_status == 'INSUFFICIENT_DATA':
            ai_quality = 'INSUFFICIENT_DATA'

        approval = evaluate_trade_approval(
            symbol=str(sym),
            sector=str(r.get('sector') or 'Other'),
            entry_price=price,
            stop_loss=levels['invalidation_stop'],
            target_price=levels['target_1'],
            profile=prof,
            ai_quality_status=ai_quality,
            multi_factor_confirmed=(agreement_score >= 0.70),
            regime=regime,
            open_positions=open_positions or [],
            daily_net_pnl=daily_net_pnl,
            trades_today=trades_today,
            consecutive_losses=consecutive_losses,
        )
        timing = evaluate_entry_timing(
            current_price=price,
            proposed_entry=price,
            stop_loss=levels['invalidation_stop'],
            direction='LONG' if direction == 'UP' else 'SHORT',
        )

        entry = {
            'symbol': sym,
            'direction': 'LONG' if direction == 'UP' else 'SHORT',
            'price': round(price, 2),
            'stop_loss': levels['invalidation_stop'],
            'target_1': levels['target_1'],
            'quantity': approval['sizing'].get('quantity', 0),
            'approval_decision': approval['decision'],
            'timing_decision': timing['decision'],
            'reasons': approval['reasons'],
            'paper_only': True,
        }
        if approval['decision'] in ('APPROVED', 'APPROVED_WITH_CAUTION') and timing['decision'] == 'ENTER_NOW' and entry['quantity'] > 0:
            approved.append(entry)
        else:
            rejected.append(entry)

    if approved:
        summary = f'Brain approved {len(approved)} paper trade candidate(s) (regime: {regime}, {trading_days} days history).'
    else:
        summary = f'Brain connected ({trading_days} days history, regime: {regime}) — {no_trade_count} stocks on NO_TRADE, {len(rejected)} gated by risk/timing. Alpha is safely holding cash (0 forced trades).'

    return {
        'connected': True,
        'paper_only': True,
        'regime': regime,
        'trading_days': trading_days,
        'health_status': health_status,
        'total_evaluated': len(rows),
        'no_trade_count': no_trade_count,
        'approved_count': len(approved),
        'rejected_count': len(rejected),
        'approved_candidates': approved,
        'rejected_candidates': rejected,
        'summary': summary,
    }


def fetch_live_brain_status(horizon: str = '1h', profile: RiskProfile | None = None) -> dict[str, Any]:
    """Load latest Brain signals from Neon PostgreSQL and run through Phase 10 Risk + Phase 11 Timing."""
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import func
    from app import db
    from app.models.intelligence_models import MarketRegimeHistoryRow, ModelHealthHistoryRow, OpportunityRankingRow
    from app.models.ml_models import ModelRegistryRow
    from app.models.trading import Position, TradeHistory

    try:
        reg = MarketRegimeHistoryRow.query.order_by(MarketRegimeHistoryRow.timestamp_utc.desc()).first()
        hl = ModelHealthHistoryRow.query.filter_by(horizon=horizon).order_by(ModelHealthHistoryRow.checked_at.desc()).first()
        models = ModelRegistryRow.query.all()
        trading_days = max([int((m.params_json or {}).get('trading_days') or 0) for m in models] or [0])

        latest_ts = db.session.query(func.max(OpportunityRankingRow.timestamp_utc)).filter_by(horizon=horizon).scalar()
        q = OpportunityRankingRow.query.filter_by(horizon=horizon)
        if latest_ts is not None:
            q = q.filter_by(timestamp_utc=latest_ts)
        opps = q.order_by(OpportunityRankingRow.rank.asc()).limit(50).all()

        # Deduplicate strictly by symbol
        seen = set()
        rows = []
        for o in opps:
            if o.symbol in seen:
                continue
            seen.add(o.symbol)
            rows.append({
                'symbol': o.symbol,
                'sector': o.sector,
                'reference_price': float(o.reference_price),
                'decision_status': o.decision_status,
                'q10_return': float(o.q10_return),
                'q50_return': float(o.q50_return),
                'q90_return': float(o.q90_return),
                'quality_score': float(o.quality_score),
                'agreement_score': float(o.agreement_score),
            })

        # Pull REAL live DB risk state so Phase 10 caps are genuinely enforced
        open_pos_rows = Position.query.filter(Position.quantity > 0).all()
        open_positions = [
            {
                'symbol': p.symbol,
                'sector': 'Other',
                'value': float(p.quantity * p.average_price),
                'side': getattr(p, 'side', 'LONG') or 'LONG',
                'risk_at_stop': abs(float(p.average_price) - float(p.stop_loss or p.average_price)) * float(p.quantity),
            }
            for p in open_pos_rows
        ]
        ist_now = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
        ist_day_start_utc = datetime(ist_now.year, ist_now.month, ist_now.day, tzinfo=timezone.utc) - timedelta(hours=5, minutes=30)
        today_closed = TradeHistory.query.filter(
            TradeHistory.side.in_(['SELL', 'COVER']),
            TradeHistory.timestamp >= ist_day_start_utc,
        ).order_by(TradeHistory.timestamp.desc()).all()
        daily_net_pnl = sum(float(t.realized_pnl or 0.0) for t in today_closed)
        trades_today = len(today_closed)
        consec_losses = 0
        for t in today_closed:
            if float(t.realized_pnl or 0.0) < 0:
                consec_losses += 1
            else:
                break

        return evaluate_brain_candidates(
            rows=rows,
            regime=reg.regime if reg else 'UNCERTAIN',
            trading_days=trading_days,
            health_status=hl.status if hl else 'INSUFFICIENT_DATA',
            profile=profile,
            daily_net_pnl=daily_net_pnl,
            trades_today=trades_today,
            consecutive_losses=consec_losses,
            open_positions=open_positions,
        )
    except Exception as e:
        try:
            db.session.rollback()
        except Exception:
            pass
        return {
            'connected': False,
            'paper_only': True,
            'error': str(e)[:200],
            'regime': 'UNCERTAIN',
            'trading_days': 0,
            'health_status': 'INSUFFICIENT_DATA',
            'total_evaluated': 0,
            'no_trade_count': 0,
            'approved_count': 0,
            'rejected_count': 0,
            'approved_candidates': [],
            'rejected_candidates': [],
            'summary': 'Brain temporarily unreachable — Alpha will not force unverified trades.',
        }
