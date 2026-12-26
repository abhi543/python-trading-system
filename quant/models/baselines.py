"""Baseline benchmark predictors (majority class, historical frequency, zero return)."""
import numpy as np
import pandas as pd

from quant.models.interfaces import DirectionModel, ReturnQuantileModel


class MajorityClassBaseline(DirectionModel):
    name = 'baseline_majority'
    algorithm = 'majority_class'

    def __init__(self):
        self.majority_idx = 1

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> 'MajorityClassBaseline':
        counts = np.bincount(y.astype(int), minlength=3)
        self.majority_idx = int(np.argmax(counts))
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        probs = np.zeros((len(X), 3), dtype=float)
        probs[:, self.majority_idx] = 1.0
        return probs


class HistoricalFrequencyBaseline(DirectionModel):
    name = 'baseline_class_freq'
    algorithm = 'historical_frequency'

    def __init__(self):
        self.freqs = np.array([1/3, 1/3, 1/3], dtype=float)

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> 'HistoricalFrequencyBaseline':
        counts = np.bincount(y.astype(int), minlength=3).astype(float)
        self.freqs = counts / max(counts.sum(), 1.0)
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        return np.tile(self.freqs, (len(X), 1))


class ZeroReturnBaseline(ReturnQuantileModel):
    name = 'baseline_zero_return'
    algorithm = 'zero_return'

    def __init__(self):
        self.q10 = -0.005
        self.q50 = 0.0
        self.q90 = 0.005

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> 'ZeroReturnBaseline':
        y_clean = y[np.isfinite(y)]
        if len(y_clean) >= 10:
            self.q10 = float(np.quantile(y_clean, 0.10))
            self.q50 = 0.0
            self.q90 = float(np.quantile(y_clean, 0.90))
        return self

    def predict_quantiles(self, X: pd.DataFrame) -> dict[str, np.ndarray]:
        n = len(X)
        q10 = np.full(n, min(self.q10, self.q50), dtype=float)
        q50 = np.full(n, self.q50, dtype=float)
        q90 = np.full(n, max(self.q90, self.q50), dtype=float)
        return {'q10': q10, 'q50': q50, 'q90': q90}
