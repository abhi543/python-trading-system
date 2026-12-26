"""Probability calibration (temperature scaling fitted strictly on validation split)."""
import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.metrics import log_loss


class TemperatureCalibrator:
    """
    Single-parameter temperature scaling for multiclass probabilities.
    Fitted ONLY on held-out validation predictions to minimize log loss.
    """

    def __init__(self, temperature: float = 1.0):
        self.temperature = float(temperature)

    @staticmethod
    def _apply_temp(probs: np.ndarray, temp: float) -> np.ndarray:
        eps = 1e-12
        log_p = np.log(np.clip(probs, eps, 1.0)) / max(temp, 0.05)
        log_p -= log_p.max(axis=1, keepdims=True)
        exp_p = np.exp(log_p)
        return exp_p / exp_p.sum(axis=1, keepdims=True)

    def fit(self, val_probs: np.ndarray, val_y: np.ndarray) -> 'TemperatureCalibrator':
        if len(val_probs) < 10:
            self.temperature = 1.0
            return self

        def _obj(t: float) -> float:
            scaled = self._apply_temp(val_probs, t)
            return float(log_loss(val_y, scaled, labels=[0, 1, 2]))

        res = minimize_scalar(_obj, bounds=(0.25, 5.0), method='bounded')
        self.temperature = float(res.x) if res.success else 1.0
        return self

    def transform(self, probs: np.ndarray) -> np.ndarray:
        return self._apply_temp(probs, self.temperature)
