"""
Model disagreement measurement across multiple forecasting models.
Disagreement reduces trust; agreement does NOT guarantee correctness.
"""
from typing import Any
import numpy as np


def compute_disagreement(
    direction_probs_by_model: dict[str, np.ndarray],
    q50_by_model: dict[str, np.ndarray] | None = None,
) -> dict[str, Any]:
    """
    Compute per-row disagreement metrics across model probability arrays of shape (n, 3).
    Returns dict of arrays + overall level ('LOW', 'MODERATE', 'HIGH').
    """
    if not direction_probs_by_model:
        return {
            'agreement_score': np.array([], dtype=float),
            'prob_dispersion': np.array([], dtype=float),
            'return_dispersion': np.array([], dtype=float),
            'level': [],
        }

    stack = np.stack([np.asarray(v, dtype=float) for v in direction_probs_by_model.values()], axis=0)
    m_count, n_rows, _ = stack.shape

    # Top predicted class per model per row: [0=DOWN, 1=NEUTRAL, 2=UP]
    top_cls = stack.argmax(axis=2)  # (m, n)
    agreement = np.zeros(n_rows, dtype=float)
    for i in range(n_rows):
        _, counts = np.unique(top_cls[:, i], return_counts=True)
        agreement[i] = float(counts.max()) / max(m_count, 1)

    # Mean std dev across models and classes
    prob_disp = stack.std(axis=0).mean(axis=1)

    # Return prediction dispersion (std dev of Q50 across models)
    if q50_by_model and len(q50_by_model) >= 2:
        r_stack = np.stack([np.asarray(v, dtype=float) for v in q50_by_model.values()], axis=0)
        ret_disp = r_stack.std(axis=0)
    else:
        ret_disp = np.zeros(n_rows, dtype=float)

    # Opposite-sign conflict penalty: any model predicts UP while another predicts DOWN
    has_up = (top_cls == 2).any(axis=0)
    has_dn = (top_cls == 0).any(axis=0)
    hard_conflict = has_up & has_dn

    levels: list[str] = []
    for i in range(n_rows):
        if hard_conflict[i] or agreement[i] < 0.50 or prob_disp[i] > 0.14:
            levels.append('HIGH')
        elif agreement[i] < 0.75 or prob_disp[i] > 0.08:
            levels.append('MODERATE')
        else:
            levels.append('LOW')

    return {
        'agreement_score': np.round(agreement, 4),
        'prob_dispersion': np.round(prob_disp, 5),
        'return_dispersion': np.round(ret_disp, 6),
        'hard_conflict': hard_conflict,
        'level': levels,
    }
