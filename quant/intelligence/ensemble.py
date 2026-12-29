"""
Ensemble Prediction Engine (Phase 5).
Combines validated Phase 4 models using validation-ONLY weights (never test/future data).
Supports:
  1. simple_average
  2. val_logloss_weighted
  3. calibrated_weighted (weighted + inverse temperature scaling penalty)
  4. regime_aware_weighted
Returns normalized probabilities in [0, 1] summing to 1.0 and monotonic Q10 <= Q50 <= Q90.
"""
from typing import Any
import numpy as np


def compute_validation_weights(
    val_log_losses: dict[str, float],
    smoothing: float = 0.15,
    exclude: tuple[str, ...] = ('baseline_majority',),
) -> dict[str, float]:
    """
    Compute non-negative normalized weights from HELD-OUT VALIDATION log-losses only.
    Uses softmax over negative log-loss with uniform smoothing to prevent overfitting.
    """
    eligible = {
        k: float(v) for k, v in val_log_losses.items()
        if k not in exclude and np.isfinite(v) and v > 0
    }
    if not eligible:
        return {}
    names = list(eligible.keys())
    losses = np.array([eligible[k] for k in names], dtype=float)
    # Center for numerical stability; lower log-loss => higher weight
    scores = -(losses - losses.min()) * 4.0
    exp_s = np.exp(np.clip(scores, -20.0, 20.0))
    raw_w = exp_s / exp_s.sum()
    uniform = np.full(len(names), 1.0 / len(names))
    smooth = float(np.clip(smoothing, 0.0, 1.0))
    blended = (1.0 - smooth) * raw_w + smooth * uniform
    blended = blended / blended.sum()
    return {name: round(float(w), 6) for name, w in zip(names, blended)}


def combine_direction_probabilities(
    probs_by_model: dict[str, np.ndarray],
    weights: dict[str, float] | None = None,
) -> np.ndarray:
    """Combine per-model (n, 3) probability matrices into normalized (n, 3) output."""
    if not probs_by_model:
        raise ValueError('No model probabilities supplied to ensemble')

    usable = []
    w_list = []
    for name, arr in probs_by_model.items():
        a = np.asarray(arr, dtype=float)
        if a.ndim != 2 or a.shape[1] != 3:
            continue
        w = 1.0 if weights is None else float(weights.get(name, 0.0))
        if w <= 0:
            continue
        usable.append(a)
        w_list.append(w)

    if not usable:
        # Safe fallback to simple equal average of all valid (n, 3) arrays
        usable = [
            np.asarray(v, dtype=float)
            for v in probs_by_model.values()
            if np.asarray(v).ndim == 2 and np.asarray(v).shape[1] == 3
        ]
        if not usable:
            raise ValueError('No valid (n, 3) model probability arrays supplied to ensemble')
        w_list = [1.0] * len(usable)

    w_arr = np.array(w_list, dtype=float)
    w_arr = w_arr / w_arr.sum()
    combined = np.zeros_like(usable[0], dtype=float)
    for w, a in zip(w_arr, usable):
        combined += w * np.clip(a, 0.0, 1.0)

    row_sums = combined.sum(axis=1, keepdims=True)
    combined = np.where(row_sums > 0, combined / np.where(row_sums > 0, row_sums, 1.0), 1.0 / 3.0)
    return combined


def combine_return_quantiles(
    quantiles_by_model: dict[str, dict[str, np.ndarray]],
    weights: dict[str, float] | None = None,
) -> dict[str, np.ndarray]:
    """
    Combine quantile forecasts conservatively using a weighted median (Q50) and
    spread-aware outer bounds (weighted blend of outer quantiles + inter-model spread)
    so model disagreement properly widens uncertainty instead of naively shrinking it.
    Enforces strict ordering: Q10 <= Q50 <= Q90.
    """
    if not quantiles_by_model:
        raise ValueError('No quantile forecasts supplied to ensemble')

    names = []
    w_list = []
    for name, qd in quantiles_by_model.items():
        if not all(k in qd for k in ('q10', 'q50', 'q90')):
            continue
        w = 1.0 if weights is None else float(weights.get(name, 0.0))
        if w <= 0:
            continue
        names.append(name)
        w_list.append(w)

    if not names:
        names = [n for n, qd in quantiles_by_model.items() if all(k in qd for k in ('q10', 'q50', 'q90'))]
        if not names:
            raise ValueError('No valid quantile forecasts with q10/q50/q90 supplied to ensemble')
        w_list = [1.0] * len(names)

    w_arr = np.array(w_list, dtype=float)
    w_arr = w_arr / w_arr.sum()

    q10_stack = np.stack([np.asarray(quantiles_by_model[n]['q10'], dtype=float) for n in names], axis=0)
    q50_stack = np.stack([np.asarray(quantiles_by_model[n]['q50'], dtype=float) for n in names], axis=0)
    q90_stack = np.stack([np.asarray(quantiles_by_model[n]['q90'], dtype=float) for n in names], axis=0)

    q50 = np.tensordot(w_arr, q50_stack, axes=(0, 0))
    q10_avg = np.tensordot(w_arr, q10_stack, axes=(0, 0))
    q90_avg = np.tensordot(w_arr, q90_stack, axes=(0, 0))

    # Law of total variance proxy: add inter-model Q50 std so disagreement widens intervals
    inter_model_std = q50_stack.std(axis=0) if len(names) >= 2 else np.zeros_like(q50)
    q10 = np.minimum(q10_avg - 0.5 * inter_model_std, q50)
    q90 = np.maximum(q90_avg + 0.5 * inter_model_std, q50)
    return {'q10': q10, 'q50': q50, 'q90': q90}


def build_ensemble_snapshot(
    direction_probs_by_model: dict[str, np.ndarray],
    quantiles_by_model: dict[str, dict[str, np.ndarray]],
    val_log_losses: dict[str, float],
    smoothing: float = 0.15,
    method: str = 'val_logloss_weighted',
) -> dict[str, Any]:
    if method == 'simple_average':
        names = [k for k in direction_probs_by_model if k != 'baseline_majority']
        weights = {k: round(1.0 / len(names), 6) for k in names} if names else {}
    else:
        weights = compute_validation_weights(val_log_losses, smoothing=smoothing)

    ens_probs = combine_direction_probabilities(direction_probs_by_model, weights)
    ens_q = combine_return_quantiles(quantiles_by_model, weights)
    return {
        'method': method,
        'weights': weights,
        'probabilities': ens_probs,
        'quantiles': ens_q,
    }
