"""
Continuous Learning Triggers & Champion/Challenger Governance (Phase 6).
Never auto-promotes challengers to PRODUCTION — requires explicit human/admin approval.
"""
import math
from typing import Any


class ChampionChallengerGate:
    def __init__(
        self,
        min_test_samples: int = 200,
        min_logloss_improvement: float = 0.005,
        max_brier_regression: float = 0.005,
        min_net_expectancy_pct: float = 0.0,
    ):
        self.min_test_samples = min_test_samples
        self.min_logloss_improvement = min_logloss_improvement
        self.max_brier_regression = max_brier_regression
        self.min_net_expectancy_pct = min_net_expectancy_pct

    def evaluate_challenger(
        self,
        champion_metrics: dict[str, Any],
        challenger_metrics: dict[str, Any],
        test_sample_count: int,
    ) -> dict[str, Any]:
        """Compare challenger vs. champion on equivalent unseen out-of-sample test data."""
        reasons: list[str] = []
        if test_sample_count < self.min_test_samples:
            reasons.append(f'Insufficient test samples ({test_sample_count} < {self.min_test_samples})')

        c_ll = float(champion_metrics.get('log_loss', 9.9))
        n_ll = float(challenger_metrics.get('log_loss', 9.9))
        if not (math.isfinite(c_ll) and math.isfinite(n_ll)):
            reasons.append('Non-finite log_loss metric')
        elif (c_ll - n_ll) < self.min_logloss_improvement:
            reasons.append(f'Log-loss gain too small ({c_ll:.4f} -> {n_ll:.4f})')

        c_br = float(champion_metrics.get('brier_score', 9.9))
        n_br = float(challenger_metrics.get('brier_score', 9.9))
        if not (math.isfinite(c_br) and math.isfinite(n_br)):
            reasons.append('Non-finite brier_score metric')
        elif (n_br - c_br) > self.max_brier_regression:
            reasons.append(f'Brier regression ({c_br:.4f} -> {n_br:.4f})')

        n_net = float(challenger_metrics.get('net_expectancy_pct', 0.0))
        if not math.isfinite(n_net):
            reasons.append('Non-finite net_expectancy_pct metric')
        elif n_net < self.min_net_expectancy_pct:
            reasons.append(f'Negative net expectancy ({n_net:+.3f}%)')

        eligible = len(reasons) == 0
        delta_ll = n_ll - c_ll
        delta_br = n_br - c_br
        return {
            'eligible_for_approval': eligible,
            'recommended_status': 'CHALLENGER' if eligible else 'REJECTED',
            'auto_promote': False,   # HARD RULE: explicit approval always required
            'reasons': reasons if reasons else ['Challenger outperformed champion across out-of-sample gates; awaiting admin approval'],
            'delta_log_loss': round(delta_ll, 5) if math.isfinite(delta_ll) else None,
            'delta_brier': round(delta_br, 5) if math.isfinite(delta_br) else None,
        }


def check_retraining_trigger(
    new_trading_days: int,
    health_status: str,
    min_new_days: int = 10,
) -> dict[str, Any]:
    if health_status in ('DEGRADED', 'SUSPENDED'):
        return {'should_retrain': True, 'trigger_reason': f'MODEL_HEALTH_{health_status}'}
    if new_trading_days >= min_new_days:
        return {'should_retrain': True, 'trigger_reason': f'NEW_DATA_{new_trading_days}_DAYS'}
    return {'should_retrain': False, 'trigger_reason': None}
