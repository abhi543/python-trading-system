"""Regularized Linear Models: Logistic Regression (direction) and Ridge Regression (returns)."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from quant.models.interfaces import DirectionModel, ReturnQuantileModel


class LogisticDirectionModel(DirectionModel):
    name = 'logistic_regression'
    algorithm = 'logistic_regression'

    def __init__(self, c_reg: float = 0.25, max_iter: int = 400):
        self.pipeline = Pipeline([
            ('scaler', StandardScaler()),
            ('clf', LogisticRegression(alpha=1.0 / c_reg, class_weight='balanced', max_iter=max_iter, random_state=42)),
        ])

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> 'LogisticDirectionModel':
        self.pipeline.fit(X.to_numpy(dtype=float), y.astype(int))
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        raw = self.pipeline.predict_proba(X.to_numpy(dtype=float))
        # Ensure 3-column output [DOWN, NEUTRAL, UP] even if a split lacks a class
        out = np.zeros((len(X), 3), dtype=float)
        classes = self.pipeline.named_steps['clf'].classes_
        for j, cls_idx in enumerate(classes):
            out[:, int(cls_idx)] = raw[:, j]
        row_sum = out.sum(axis=1, keepdims=True)
        return np.where(row_sum > 0, out / np.where(row_sum > 0, row_sum, 1.0), 1.0 / 3.0)


class RidgeReturnModel(ReturnQuantileModel):
    name = 'ridge_regression'
    algorithm = 'ridge_regression'

    def __init__(self, alpha: float = 50.0):
        self.pipeline = Pipeline([
            ('scaler', StandardScaler()),
            ('reg', Ridge(alpha=alpha, random_state=42)),
        ])
        self.res_q10 = -0.005
        self.res_q90 = 0.005

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> 'RidgeReturnModel':
        Xa = X.to_numpy(dtype=float)
        self.pipeline.fit(Xa, y.astype(float))
        preds = self.pipeline.predict(Xa)
        resid = y.astype(float) - preds
        self.res_q10 = float(np.quantile(resid, 0.10))
        self.res_q90 = float(np.quantile(resid, 0.90))
        return self

    def predict_quantiles(self, X: pd.DataFrame) -> dict[str, np.ndarray]:
        q50 = self.pipeline.predict(X.to_numpy(dtype=float)).astype(float)
        q10 = q50 + min(self.res_q10, 0.0)
        q90 = q50 + max(self.res_q90, 0.0)
        return {'q10': np.minimum(q10, q50), 'q50': q50, 'q90': np.maximum(q90, q50)}
