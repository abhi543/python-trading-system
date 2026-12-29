"""
Adaptive Strategy Suitability Scoring, Signal Coordination & No-Trade Intelligence (Phase 22).

Reuses Phase 15 regimes and Phase 21 performance classifications directly.
Never bypasses Risk Engine or alters live configs automatically.
"""
from __future__ import annotations

from typing import Any

from quant.strategy_coord.registry import STRATEGY_REGISTRY


def evaluate_no_trade_conditions(
    *,
    regime_label: str,
    volatility_state: str,
    data_stale: bool = False,
    mtf_alignment: str = 'MIXED',
    risk_restricted: bool = False,
    trading_days: int = 5,
) -> dict[str, Any]:
    reasons: list[str] = []
    if risk_restricted:
        reasons.append('Risk Engine restricted new entries')
    if data_stale:
        reasons.append('Market data stale or missing')
    if regime_label.upper() in ('TRANSITION', 'UNCERTAIN'):
        reasons.append(f'Uncertain market regime ({regime_label})')
    if volatility_state.upper() == 'HIGH_VOLATILITY':
        reasons.append('Excessive market volatility')
    if mtf_alignment.upper() == 'CONFLICTED':
        reasons.append('Conflicting multi-timeframe signals')

    return {
        'no_trade': len(reasons) > 0,
        'reasons': reasons,
        'practice_history_warning': trading_days < 30,
        'trading_days': trading_days,
    }


def score_and_rank_strategies(
    *,
    regime_label: str,
    volatility_state: str = 'NORMAL_VOLATILITY',
    perf_by_strategy: dict[str, Any] | None = None,
    trading_days: int = 5,
) -> list[dict[str, Any]]:
    """Score & rank existing strategies conservatively (clamped participation weights)."""
    perf_map = perf_by_strategy or {}
    reg_u = regime_label.upper()
    vol_u = volatility_state.upper()
    ranked: list[dict[str, Any]] = []

    for sid, meta in STRATEGY_REGISTRY.items():
        score = 50.0
        reasons: list[str] = []

        if reg_u in meta['preferred_regimes']:
            score += 25.0
            reasons.append(f'Suited for {reg_u}')
        elif reg_u in meta['avoid_regimes']:
            score -= 30.0
            reasons.append(f'Unfavorable in {reg_u}')
        if vol_u in meta['preferred_regimes']:
            score += 10.0
        elif vol_u in meta['avoid_regimes']:
            score -= 15.0
            reasons.append(f'Penalized for {vol_u}')

        # Integrate Phase 21 performance evidence honestly
        p_info = perf_map.get(sid) or {}
        p_cls = p_info.get('classification', 'INSUFFICIENT_DATA')
        if p_cls == 'STRONG_PERFORMER':
            score += 15.0
            reasons.append('Validated strong performer')
        elif p_cls == 'CONSISTENT_PERFORMER':
            score += 8.0
            reasons.append('Validated consistent performer')
        elif p_cls == 'UNDERPERFORMER':
            score -= 20.0
            reasons.append('Historical underperformer')
        elif p_cls == 'HIGH_RISK_PERFORMER':
            score -= 25.0
            reasons.append('High drawdown risk')
        else:
            # Cap score conservatively when sample is insufficient
            score = min(score, 68.0)
            reasons.append('INSUFFICIENT_DATA (conservative score cap)')

        score = round(max(0.0, min(100.0, score)), 1)
        if score >= 62.0:
            role = 'PRIMARY_STRATEGY'
            weight = 0.30
        elif score >= 50.0:
            role = 'SECONDARY_STRATEGY'
            weight = 0.15
        elif score >= 35.0:
            role = 'SUPPORTING_STRATEGY'
            weight = 0.05
        else:
            role = 'DISABLED_STRATEGY'
            weight = 0.0

        ranked.append({
            'strategy_id': sid,
            'name': meta['name'],
            'category': meta['category'],
            'correlation_family': meta['correlation_family'],
            'suitability_score': score,
            'performance_classification': p_cls,
            'role': role,
            'recommended_weight_cap': weight,
            'reasons': reasons,
            'evidence_sufficient': p_cls not in ('INSUFFICIENT_DATA',),
        })

    ranked.sort(key=lambda x: x['suitability_score'], reverse=True)
    # Only one PRIMARY_STRATEGY promoted per regime cycle
    seen_primary = False
    for r in ranked:
        if r['role'] == 'PRIMARY_STRATEGY':
            if seen_primary:
                r['role'] = 'SECONDARY_STRATEGY'
                r['recommended_weight_cap'] = 0.15
            else:
                seen_primary = True
    return ranked


def coordinate_signals(signals: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Deduplicate signals by (symbol, correlation_family) and resolve BUY/SELL conflicts.
    Prevents 5 correlated strategies from counting as 5 independent votes.
    """
    by_sym: dict[str, list[dict[str, Any]]] = {}
    for s in (signals or []):
        sym = str(s.get('symbol', 'UNKNOWN')).upper()
        by_sym.setdefault(sym, []).append(s)

    decisions: dict[str, Any] = {}
    for sym, slist in sorted(by_sym.items()):
        bull_families: set[str] = set()
        bear_families: set[str] = set()
        seen_keys: set[tuple[str, str]] = set()
        deduped = []

        for s in slist:
            sid = str(s.get('strategy_id', 'UNKNOWN'))
            fam = STRATEGY_REGISTRY.get(sid, {}).get('correlation_family', sid)
            d = str(s.get('direction', 'NEUTRAL')).upper()
            key = (fam, d)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            deduped.append({**s, 'correlation_family': fam})
            if d in ('BUY', 'LONG', 'BULLISH'):
                bull_families.add(fam)
            elif d in ('SELL', 'SHORT', 'BEARISH'):
                bear_families.add(fam)

        if bull_families and bear_families:
            dec = 'NO_TRADE'
            reason = f'Conflicting strategy families: BUY={sorted(bull_families)} vs SELL={sorted(bear_families)}'
        elif bull_families:
            dec = 'BUY_COORDINATED'
            reason = f'Aligned bullish families: {sorted(bull_families)}'
        elif bear_families:
            dec = 'SELL_COORDINATED'
            reason = f'Aligned bearish families: {sorted(bear_families)}'
        else:
            dec = 'NO_TRADE'
            reason = 'No actionable directional signals'

        decisions[sym] = {
            'symbol': sym,
            'coordinated_decision': dec,
            'reason': reason,
            'unique_bull_families': len(bull_families),
            'unique_bear_families': len(bear_families),
            'signals_considered': len(slist),
            'signals_after_family_dedupe': len(deduped),
            'risk_engine_final_authority': True,
        }
    return decisions
