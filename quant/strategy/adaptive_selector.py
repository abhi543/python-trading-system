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

    def _expectancy(x: dict[str, Any]) -> float:
        return float(x.get('expectancy', x.get('net_expectancy_pct', 0.0)) or 0.0)

    regime_fit = [s for s in eligible if not s.get('suitable_regimes') or regime in s['suitable_regimes']]
    if regime_fit:
        best = max(regime_fit, key=_expectancy)
        return {'decision': 'STRATEGY_ACTIVE', 'selected': best['name'], 'reason': f"Selected {best['name']} based on validated OOS expectancy in {regime}"}

    best = max(eligible, key=_expectancy)
    return {'decision': 'WAIT_FOR_CONFIRMATION', 'selected': best['name'], 'reason': f"{best['name']} not yet proven in {regime}"}
