"""
Interpretable Prediction-Quality Score (0-100).
Measures statistical & operational reliability evidence — NOT probability of profit!
"""
from typing import Any
import numpy as np


def compute_quality_score(
    prob_up: float,
    prob_down: float,
    prob_neutral: float,
    agreement_score: float,
    interval_width_pct: float,
    expected_net_return_pct: float,
    data_quality_status: str = 'VALID',
    trading_days_history: int = 5,
    health_status: str = 'INSUFFICIENT_DATA',
    regime: str = 'TRANSITION',
) -> dict[str, Any]:
    """
    Compute 0-100 reliability evidence score with explicit component breakdown.
    """
    components: dict[str, float] = {}
    reasons_pos: list[str] = []
    reasons_neg: list[str] = []

    # 1. Directional conviction (0-25)
    top_dir = max(prob_up, prob_down)
    dir_pts = float(np.clip((top_dir - 0.33) / (0.70 - 0.33), 0.0, 1.0) * 25.0)
    components['directional_conviction'] = round(dir_pts, 1)
    if top_dir >= 0.55:
        reasons_pos.append(f'Stronger directional probability ({top_dir*100:.0f}%)')
    else:
        reasons_neg.append(f'Weak directional probability ({top_dir*100:.0f}%)')

    # 2. Model agreement (0-20)
    agree_pts = float(np.clip(agreement_score, 0.0, 1.0) * 20.0)
    components['model_agreement'] = round(agree_pts, 1)
    if agreement_score >= 0.75:
        reasons_pos.append(f'High model agreement ({agreement_score*100:.0f}%)')
    elif agreement_score < 0.55:
        reasons_neg.append(f'Models disagree ({agreement_score*100:.0f}% agreement)')

    # 3. Uncertainty / interval tightness (0-15)
    unc_pts = float(np.clip(1.0 - (max(interval_width_pct, 0.0) / 0.06), 0.0, 1.0) * 15.0)
    components['interval_tightness'] = round(unc_pts, 1)
    if interval_width_pct > 0.03:
        reasons_neg.append(f'Wide forecast range ({interval_width_pct*100:.2f}%)')

    # 4. Net edge after costs (0-15)
    net_pts = float(np.clip(expected_net_return_pct / 0.005, 0.0, 1.0) * 15.0) if expected_net_return_pct > 0 else 0.0
    components['net_return_after_costs'] = round(net_pts, 1)
    if expected_net_return_pct > 0:
        reasons_pos.append(f'Positive estimated net move (+{expected_net_return_pct*100:.2f}%)')
    else:
        reasons_neg.append('Estimated move does not cover costs')

    # 5. Historical sample evidence (0-15)
    hist_pts = float(np.clip(trading_days_history / 60.0, 0.0, 1.0) * 15.0)
    components['historical_evidence'] = round(hist_pts, 1)
    if trading_days_history < 20:
        reasons_neg.append(f'Low data history ({trading_days_history} trading days)')
    else:
        reasons_pos.append(f'Sufficient history ({trading_days_history} trading days)')

    # 6. Operational data & model health (0-10)
    ops_pts = 0.0
    if data_quality_status in ('VALID', 'OK', 'DELAYED'):
        ops_pts += 5.0
    else:
        reasons_neg.append(f'Data quality issue ({data_quality_status})')
    if health_status == 'HEALTHY':
        ops_pts += 5.0
    elif health_status == 'WARNING':
        ops_pts += 2.5
        reasons_neg.append('Model health warning')
    else:
        reasons_neg.append(f'Model health: {health_status}')
    components['data_and_health'] = round(ops_pts, 1)

    total = round(float(np.clip(sum(components.values()), 0.0, 100.0)), 1)
    if total >= 80:
        band = 'STRONG_EVIDENCE'
    elif total >= 60:
        band = 'MODERATE_EVIDENCE'
    elif total >= 40:
        band = 'WEAK_EVIDENCE'
    else:
        band = 'LOW_RELIABILITY'

    return {
        'quality_score': total,
        'quality_band': band,
        'components': components,
        'positive_factors': reasons_pos,
        'negative_factors': reasons_neg,
        'regime': regime,
    }
