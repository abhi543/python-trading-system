"""Adaptive Strategy Selection Engine (Phase 12) — never forces selection on thin data."""
from typing import Any


def recommend_strategy_for_regime(
    regime: str,
    strategies: list[dict[str, Any]],
    min_trades: int = 30,
) -> dict[str, Any]:
    if regime in ('UNCERTAIN', 'TRANSITION'):
        return {'decision': 'NO_STRATEGY_RECOMMENDED', 'selected': None, 'reason': f'Market regime is {regime}; waiting for clearer conditions'}

    eligible = [s for s in strategies if int(s.get('total_trades', 0)) >= min_trades and float(s.get('net_profit', 0.0)) > 0]
    if not eligible:
        return {'decision': 'NO_STRATEGY_RECOMMENDED', 'selected': None, 'reason': f'No validated strategy has >= {min_trades} profitable OOS trades'}

    best = max(eligible, key=lambda x: float(x.get('expectancy', 0.0)))
    if best.get('suitable_regimes') and regime not in best['suitable_regimes']:
        return {'decision': 'WAIT_FOR_CONFIRMATION', 'selected': best['name'], 'reason': f"{best['name']} not yet proven in {regime}"}
    return {'decision': 'STRATEGY_ACTIVE', 'selected': best['name'], 'reason': f"Selected {best['name']} based on validated OOS expectancy in {regime}"}
