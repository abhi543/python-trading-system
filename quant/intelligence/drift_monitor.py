"""
Model Drift & Performance Health Monitor (Phase 5).
Computes PSI feature drift, prediction distribution shift, and rolling degradation.
Never suspends a model on a tiny sample size — reports INSUFFICIENT_DATA honestly.
"""
from typing import Any
import numpy as np


def compute_psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """Population Stability Index between reference and current numeric distributions."""
    e = np.asarray(expected, dtype=float)
    a = np.asarray(actual, dtype=float)
    e = e[np.isfinite(e)]
    a = a[np.isfinite(a)]
    if len(e) < 20 or len(a) < 20:
        return 0.0
    quantiles = np.linspace(0.0, 1.0, bins + 1)
    edges = np.unique(np.quantile(e, quantiles))
    if len(edges) < 3:
        return 0.0
    e_counts, _ = np.histogram(e, bins=edges)
    a_counts, _ = np.histogram(a, bins=edges)
    e_pct = np.clip(e_counts / max(e_counts.sum(), 1), 1e-4, 1.0)
    a_pct = np.clip(a_counts / max(a_counts.sum(), 1), 1e-4, 1.0)
    return float(np.sum((a_pct - e_pct) * np.log(a_pct / e_pct)))


class ModelDriftMonitor:
    def __init__(self, min_samples: int = 100, warn_psi: float = 0.15, suspend_psi: float = 0.35):
        self.min_samples = min_samples
        self.warn_psi = warn_psi
        self.suspend_psi = suspend_psi

    def assess_health(
        self,
        sample_count: int,
        feature_psi_map: dict[str, float] | None = None,
        recent_log_loss: float | None = None,
        baseline_log_loss: float | None = None,
        recent_coverage: float | None = None,
    ) -> dict[str, Any]:
        if sample_count < self.min_samples:
            return {
                'status': 'INSUFFICIENT_DATA',
                'max_psi': 0.0,
                'drifted_features': [],
                'reasons': [f'Only {sample_count} samples (need {self.min_samples})'],
            }

        psi_map = feature_psi_map or {}
        drifted = [k for k, v in psi_map.items() if v >= self.warn_psi]
        max_psi = max(psi_map.values()) if psi_map else 0.0
        reasons: list[str] = []
        status = 'HEALTHY'

        if max_psi >= self.suspend_psi:
            status = 'DEGRADED'
            reasons.append(f'High feature drift (max PSI={max_psi:.3f})')
        elif max_psi >= self.warn_psi:
            status = 'WARNING'
            reasons.append(f'Moderate feature drift (max PSI={max_psi:.3f})')

        if recent_log_loss is not None and baseline_log_loss is not None:
            if recent_log_loss > baseline_log_loss * 1.15:
                status = 'DEGRADED'
                reasons.append(f'Log-loss degraded ({recent_log_loss:.4f} vs {baseline_log_loss:.4f})')
            elif recent_log_loss > baseline_log_loss * 1.05 and status == 'HEALTHY':
                status = 'WARNING'
                reasons.append(f'Log-loss ticked up ({recent_log_loss:.4f} vs {baseline_log_loss:.4f})')

        if recent_coverage is not None and (recent_coverage < 0.60 or recent_coverage > 0.96):
            if status == 'HEALTHY':
                status = 'WARNING'
            reasons.append(f'Q10-Q90 coverage off target ({recent_coverage:.2%})')

        return {
            'status': status,
            'max_psi': round(float(max_psi), 4),
            'drifted_features': drifted[:10],
            'reasons': reasons,
        }
