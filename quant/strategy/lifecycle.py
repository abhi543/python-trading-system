"""Strategy Lifecycle & Champion/Challenger Governance (Phase 12). Never auto-promotes."""
import math
from typing import Any

STRATEGY_STATES: tuple[str, ...] = (
    'DEVELOPMENT', 'BACKTESTING', 'VALIDATION', 'PAPER_TRADING',
    'CHAMPION', 'CHALLENGER', 'PAUSED', 'RETIRED',
)


def evaluate_strategy_promotion(
    champion: dict[str, Any],
    challenger: dict[str, Any],
    min_trades: int = 50,
) -> dict[str, Any]:
    reasons: list[str] = []
    n_trades = int(challenger.get('total_trades', 0))
    if n_trades < min_trades:
        reasons.append(f'Insufficient out-of-sample trades ({n_trades} < {min_trades})')
    ch_exp = float(challenger.get('expectancy', 0.0))
    champ_exp = float(champion.get('expectancy', 0.0))
    ch_dd = float(challenger.get('max_drawdown_pct', 100.0))
    champ_dd = float(champion.get('max_drawdown_pct', 100.0))
    ch_net = float(challenger.get('net_profit', 0.0))
    if not all(math.isfinite(v) for v in (ch_exp, champ_exp, ch_dd, champ_dd, ch_net)):
        reasons.append('Non-finite performance metric detected (NaN/Inf)')
    else:
        if ch_exp <= champ_exp:
            reasons.append('Challenger expectancy does not exceed champion')
        if ch_dd > champ_dd + 2.0:
            reasons.append('Challenger max drawdown regressed by >2 pp')
        if ch_net <= 0:
            reasons.append('Challenger net profit after costs is not positive')

    eligible = len(reasons) == 0
    return {
        'eligible_for_approval': eligible,
        'recommended_action': 'REQUEST_USER_APPROVAL' if eligible else 'RETAIN_CHAMPION',
        'auto_promote': False,
        'reasons': reasons if reasons else ['Challenger outperformed champion on out-of-sample gates; awaiting explicit approval'],
    }
