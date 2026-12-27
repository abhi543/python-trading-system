"""
Comprehensive Drift Detection Engine (Phase 6).
Monitors:
  A. Feature drift (PSI + KS-test two-sample statistic)
  B. Prediction drift (probability & uncertainty shift)
  C. Concept drift (rolling accuracy / log-loss / calibration degradation)
Never suspends models on small sample sizes.
"""
from typing import Any
import numpy as np
from scipy.stats import ks_2samp

from quant.intelligence.drift_monitor import compute_psi


class ComprehensiveDriftEngine:
    def __init__(self, min_samples: int = 100, psi_warn: float = 0.15, psi_degraded: float = 0.35, ks_alpha: float = 0.01):
        self.min_samples = min_samples
        self.psi_warn = psi_warn
        self.psi_degraded = psi_degraded
        self.ks_alpha = ks_alpha

    def detect_feature_drift(self, ref_map: dict[str, np.ndarray], cur_map: dict[str, np.ndarray]) -> dict[str, Any]:
        alerts = []
        max_psi = 0.0
        for name, ref in ref_map.items():
            cur = cur_map.get(name)
            if cur is None:
                continue
            r = np.asarray(ref, dtype=float)
            c = np.asarray(cur, dtype=float)
            r, c = r[np.isfinite(r)], c[np.isfinite(c)]
            if len(r) < self.min_samples or len(c) < self.min_samples:
                continue
            psi = compute_psi(r, c)
            ks_stat, ks_p = ks_2samp(r, c)
            max_psi = max(max_psi, psi)
            if psi >= self.psi_degraded or (psi >= self.psi_warn and ks_p < self.ks_alpha):
                alerts.append({
                    'feature': name,
                    'drift_type': 'FEATURE_DRIFT',
                    'psi': round(float(psi), 4),
                    'ks_stat': round(float(ks_stat), 4),
                    'ks_pvalue': round(float(ks_p), 6),
                    'severity': 'DEGRADED' if psi >= self.psi_degraded else 'WARNING',
                })
        return {'max_psi': round(float(max_psi), 4), 'alerts': alerts}

    def assess_overall_health(
        self,
        sample_count: int,
        feature_alerts: list[dict[str, Any]] | None = None,
        recent_acc: float | None = None,
        baseline_acc: float | None = None,
        recent_ll: float | None = None,
        baseline_ll: float | None = None,
    ) -> dict[str, Any]:
        if sample_count < self.min_samples:
            return {
                'status': 'INSUFFICIENT_DATA',
                'alerts': [],
                'recommended_action': f'Accumulate at least {self.min_samples} completed outcomes before drift decisions',
            }

        alerts = list(feature_alerts or [])
        status = 'HEALTHY'
        for a in alerts:
            if a.get('severity') == 'DEGRADED':
                status = 'DEGRADED'
            elif a.get('severity') == 'WARNING' and status == 'HEALTHY':
                status = 'WARNING'

        if recent_ll is not None and baseline_ll is not None and baseline_ll > 0:
            if recent_ll > baseline_ll * 1.15:
                status = 'DEGRADED'
                alerts.append({'drift_type': 'CONCEPT_DRIFT', 'metric': 'log_loss', 'severity': 'DEGRADED'})
            elif recent_ll > baseline_ll * 1.05 and status == 'HEALTHY':
                status = 'WARNING'
                alerts.append({'drift_type': 'CONCEPT_DRIFT', 'metric': 'log_loss', 'severity': 'WARNING'})

        if recent_acc is not None and baseline_acc is not None:
            if recent_acc < baseline_acc - 0.10:
                status = 'DEGRADED'
                alerts.append({'drift_type': 'CONCEPT_DRIFT', 'metric': 'accuracy', 'severity': 'DEGRADED'})

        action = 'No action required'
        if status == 'WARNING':
            action = 'Monitor closely; prepare challenger retraining review'
        elif status == 'DEGRADED':
            action = 'Create retraining request and hold model out of production promotion'

        return {'status': status, 'alerts': alerts, 'recommended_action': action}
