"""
Transparent Opportunity Ranking & Multi-Horizon Conflict Detector (Phase 19).

Consumes real Phase 16 consensus outputs across 30M/1H/2H/3H.
Never treats AI confidence as a guaranteed probability of profit.
"""
from __future__ import annotations

import math
from typing import Any


def detect_horizon_conflicts(universe: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Detect stocks where one horizon leans BUY_CANDIDATE and another leans SELL_CANDIDATE."""
    conflicts: list[dict[str, Any]] = []
    for sym, by_h in sorted(universe.items()):
        buys = [h for h, r in by_h.items() if r.get('decision') == 'BUY_CANDIDATE']
        sells = [h for h, r in by_h.items() if r.get('decision') == 'SELL_CANDIDATE']
        if buys and sells:
            conflicts.append({
                'symbol': sym,
                'buy_horizons': buys,
                'sell_horizons': sells,
                'action': 'BLOCK_DOUBLE_ALLOCATION',
                'reason': f'Conflicting directions across horizons (BUY={buys} vs SELL={sells})',
            })
    return conflicts


def rank_consensus_opportunities(
    universe: dict[str, dict[str, Any]],
    *,
    horizon: str = '2H',
    conflict_symbols: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Rank eligible BUY_CANDIDATE / SELL_CANDIDATE opportunities honestly."""
    conflict_symbols = conflict_symbols or set()
    h = horizon.upper()
    ranked: list[dict[str, Any]] = []

    for sym, by_h in sorted(universe.items()):
        rec = by_h.get(h)
        if not rec:
            continue
        dec = rec.get('decision')
        if dec not in ('BUY_CANDIDATE', 'SELL_CANDIDATE'):
            continue
        if sym in conflict_symbols:
            ranked.append({
                'symbol': sym,
                'horizon': h,
                'decision': dec,
                'status': 'CONFLICT_BLOCKED',
                'opportunity_score': 0.0,
                'expected_net_move_pct': rec.get('expected_net_move_pct', 0.0),
                'trade_quality_score': rec.get('trade_quality_score', 0.0),
                'reason': 'Blocked by conflicting direction across another horizon on the same stock',
            })
            continue

        net_move = float(rec.get('expected_net_move_pct', 0.0) or 0.0)
        tqs = float(rec.get('trade_quality_score', 0.0) or 0.0)
        cs = abs(float(rec.get('consensus_score', 0.0) or 0.0))
        if not (math.isfinite(net_move) and math.isfinite(tqs) and math.isfinite(cs)):
            continue
        if not rec.get('clears_cost') or net_move <= 0:
            continue

        # Transparent evidence score (NOT a profit probability)
        opp_score = round(min(100.0, 0.45 * tqs + 35.0 * cs + 20.0 * min(1.0, net_move / 0.50)), 2)
        ranked.append({
            'symbol': sym,
            'horizon': h,
            'decision': dec,
            'status': 'ELIGIBLE',
            'opportunity_score': opp_score,
            'consensus_score': round(cs, 4),
            'expected_net_move_pct': round(net_move, 4),
            'trade_quality_score': round(tqs, 1),
            'data_quality': 'DELAYED_5M_YAHOO',
            'reason': rec.get('decision_reason', ''),
        })

    ranked.sort(key=lambda x: (x['status'] == 'ELIGIBLE', x['opportunity_score']), reverse=True)
    for i, item in enumerate(ranked, start=1):
        item['rank'] = i if item['status'] == 'ELIGIBLE' else None
    return ranked
