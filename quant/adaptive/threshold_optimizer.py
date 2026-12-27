"""
Nested Chronological Prediction Threshold Optimizer (Phase 8).
Tests thresholds 0.50..0.85 strictly on validation/calibration history (NEVER test set).
Safely retains the existing default threshold (0.55) when data is insufficient.
"""
from typing import Any
import numpy as np
from quant.models.config import IntradayCostConfig

CANDIDATE_THRESHOLDS: tuple[float, ...] = (0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85)


def optimize_probability_threshold(
    val_probs: np.ndarray,
    val_returns: np.ndarray,
    default_threshold: float = 0.55,
    min_signals: int = 30,
    min_total_rows: int = 300,
    cost_config: IntradayCostConfig | None = None,
) -> dict[str, Any]:
    probs = np.asarray(val_probs, dtype=float)
    rets = np.asarray(val_returns, dtype=float)
    if len(probs) < min_total_rows or len(rets) != len(probs):
        return {
            'recommended_threshold': default_threshold,
            'status': 'INSUFFICIENT_DATA_RETAINED_DEFAULT',
            'evaluations': [],
        }

    rt_cost = (cost_config or IntradayCostConfig()).round_trip_cost_pct()
    p_dn, p_up = probs[:, 0], probs[:, 2]
    evals: list[dict[str, Any]] = []
    best_th = default_threshold
    best_net = 0.0

    for th in CANDIDATE_THRESHOLDS:
        sides = np.where((p_up >= th) & (p_up > p_dn), 1.0,
                         np.where((p_dn >= th) & (p_dn > p_up), -1.0, 0.0))
        mask = sides != 0.0
        n_sig = int(mask.sum())
        if n_sig < min_signals:
            evals.append({'threshold': th, 'signals': n_sig, 'net_expectancy_pct': None, 'eligible': False})
            continue
        net = sides[mask] * rets[mask] - rt_cost
        mean_net_pct = float(net.mean()) * 100.0
        evals.append({'threshold': th, 'signals': n_sig, 'net_expectancy_pct': round(mean_net_pct, 4), 'win_rate': round(float((net > 0).mean()), 4), 'eligible': True})
        if mean_net_pct > best_net:
            best_net = mean_net_pct
            best_th = th

    return {
        'recommended_threshold': best_th,
        'status': 'OPTIMIZED_ON_VALIDATION' if best_net > 0 else 'NO_POSITIVE_EDGE_RETAINED_DEFAULT',
        'best_net_expectancy_pct': round(best_net, 4),
        'evaluations': evals,
    }
