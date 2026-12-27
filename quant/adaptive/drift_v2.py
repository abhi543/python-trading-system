"""
Page-Hinkley Sequential Concept Drift Detector & Alert Classifier (Phase 8).
Strictly distinguishes DATA DRIFT (features shifted) from PROVEN CONCEPT DRIFT
(actual outcome error deteriorated). Three alert tiers:
  - INFORMATIONAL
  - WARNING
  - CRITICAL
Never triggers automatic retraining by itself.
"""
from typing import Any
import numpy as np


def page_hinkley_test(
    values: np.ndarray,
    delta: float = 0.005,
    threshold: float = 0.50,
    min_samples: int = 30,
) -> dict[str, Any]:
    """One-sided Page-Hinkley sequential change-point test detecting upward drift in error/loss."""
    x = np.asarray(values, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < min_samples:
        return {'detected': False, 'status': 'INSUFFICIENT_DATA', 'ph_stat': 0.0, 'change_index': None, 'sample_count': int(len(x))}

    mean = 0.0
    cum_sum = 0.0
    min_cum = 0.0
    detected = False
    change_idx = None
    max_ph = 0.0

    for i, val in enumerate(x, start=1):
        mean = mean + (val - mean) / i
        cum_sum += val - mean - delta
        min_cum = min(min_cum, cum_sum)
        ph = cum_sum - min_cum
        if ph > max_ph:
            max_ph = ph
        if not detected and ph > threshold and i >= min_samples:
            detected = True
            change_idx = i - 1

    return {
        'detected': bool(detected),
        'status': 'CONCEPT_DRIFT_DETECTED' if detected else 'STABLE',
        'ph_stat': round(float(max_ph), 4),
        'change_index': change_idx,
        'sample_count': int(len(x)),
    }


def classify_drift_alert(
    drift_kind: str,
    severity_metric: float,
    warn_threshold: float,
    critical_threshold: float,
    horizon: str = '1h',
) -> dict[str, Any]:
    """Emit structured alert with level INFORMATIONAL / WARNING / CRITICAL."""
    if severity_metric >= critical_threshold:
        level = 'CRITICAL'
        action = 'Investigate immediately and consider a challenger retraining request (do not auto-retrain blindly).'
    elif severity_metric >= warn_threshold:
        level = 'WARNING'
        action = 'Monitor rolling outcomes over the next session before proposing retraining.'
    else:
        level = 'INFORMATIONAL'
        action = 'No action needed; keep collecting verified outcomes.'

    return {
        'level': level,
        'drift_kind': drift_kind,  # 'DATA_DRIFT' vs 'CONCEPT_DRIFT'
        'horizon': horizon,
        'metric_value': round(float(severity_metric), 4),
        'recommended_action': action,
    }
