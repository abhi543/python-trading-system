"""
Chronological Probability Calibration (Phase 8): Platt (Sigmoid) & Isotonic scaling.
Strictly fitted on chronological calibration splits — never on test data.
Includes sample-size guard so small sets safely fall back to uncalibrated/temperature probs.
"""
from typing import Any
import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression


class ChronologicalCalibrator:
    def __init__(self, method: str = 'isotonic', min_samples: int = 80):
        self.method = method  # 'isotonic' or 'platt'
        self.min_samples = min_samples
        self._models: dict[int, Any] = {}
        self.fitted = False

    def fit(self, cal_probs: np.ndarray, cal_y: np.ndarray) -> 'ChronologicalCalibrator':
        p = np.asarray(cal_probs, dtype=float)
        y = np.asarray(cal_y, dtype=int)
        if len(p) < self.min_samples:
            self.fitted = False
            return self

        self._models = {}
        for cls_idx in (0, 1, 2):
            yb = (y == cls_idx).astype(int)
            if yb.sum() < 5 or (len(yb) - yb.sum()) < 5:
                continue
            pc = np.clip(p[:, cls_idx], 1e-6, 1.0 - 1e-6)
            if self.method == 'platt':
                lr = LogisticRegression(random_state=42)
                lr.fit(pc.reshape(-1, 1), yb)
                self._models[cls_idx] = ('platt', lr)
            else:
                iso = IsotonicRegression(out_of_bounds='clip', y_min=0.0, y_max=1.0)
                iso.fit(pc, yb)
                self._models[cls_idx] = ('isotonic', iso)
        self.fitted = bool(self._models)
        return self

    def transform(self, probs: np.ndarray) -> np.ndarray:
        p = np.clip(np.asarray(probs, dtype=float), 0.0, 1.0)
        if not self.fitted:
            s = p.sum(axis=1, keepdims=True)
            return np.where(s > 0, p / np.where(s > 0, s, 1.0), 1.0 / 3.0)

        out = p.copy()
        for cls_idx, (kind, mdl) in self._models.items():
            pc = np.clip(p[:, cls_idx], 1e-6, 1.0 - 1e-6)
            if kind == 'platt':
                out[:, cls_idx] = mdl.predict_proba(pc.reshape(-1, 1))[:, 1]
            else:
                out[:, cls_idx] = mdl.predict(pc)
        s = out.sum(axis=1, keepdims=True)
        return np.where(s > 0, out / np.where(s > 0, s, 1.0), 1.0 / 3.0)
