"""
Tree-based global models: LightGBM (direction + Q10/Q50/Q90 quantile regression)
and Random Forest comparison benchmark.
Falls back cleanly to scikit-learn HistGradientBoosting only if LightGBM cannot load.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor, RandomForestClassifier

from quant.models.interfaces import DirectionModel, ReturnQuantileModel

try:
    import lightgbm as lgb
    HAS_LIGHTGBM = True
except Exception:
    lgb = None
    HAS_LIGHTGBM = False


def _enforce_quantile_order(q10: np.ndarray, q50: np.ndarray, q90: np.ndarray) -> dict[str, np.ndarray]:
    stacked = np.sort(np.column_stack([q10, q50, q90]), axis=1)
    return {'q10': stacked[:, 0], 'q50': stacked[:, 1], 'q90': stacked[:, 2]}


class LightGBMDirectionModel(DirectionModel):
    name = 'lightgbm_direction'
    algorithm = 'lightgbm' if HAS_LIGHTGBM else 'hist_gradient_boosting'

    def __init__(self, n_estimators: int = 120, learning_rate: float = 0.05, num_leaves: int = 23):
        self.n_estimators = n_estimators
        self.learning_rate = learning_rate
        self.num_leaves = num_leaves
        self.model = None
        self.classes_ = np.array([0, 1, 2])

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> 'LightGBMDirectionModel':
        cat_cols = [c for c in X.columns if c.startswith('cat_')]
        if HAS_LIGHTGBM:
            self.model = lgb.LGBMClassifier(
                objective='multiclass',
                num_class=3,
                n_estimators=self.n_estimators,
                learning_rate=self.learning_rate,
                num_leaves=self.num_leaves,
                subsample_for_bin=50000,
                colsample_bytree=0.8,
                subsample=0.8,
                class_weight='balanced',
                min_child_samples=25,
                random_state=42,
                n_jobs=1,
                verbose=-1,
            )
            self.model.fit(X, y.astype(int), categorical_feature=cat_cols or 'auto')
        else:
            self.model = HistGradientBoostingClassifier(
                max_iter=self.n_estimators, learning_rate=self.learning_rate, max_leaf_nodes=self.num_leaves, random_state=42
            )
            self.model.fit(X.to_numpy(dtype=float), y.astype(int))
        self.classes_ = np.asarray(self.model.classes_)
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        raw = self.model.predict_proba(X if HAS_LIGHTGBM else X.to_numpy(dtype=float))
        out = np.zeros((len(X), 3), dtype=float)
        for j, cls_idx in enumerate(self.classes_):
            out[:, int(cls_idx)] = raw[:, j]
        rs = out.sum(axis=1, keepdims=True)
        return np.where(rs > 0, out / np.where(rs > 0, rs, 1.0), 1.0 / 3.0)

    def feature_importance(self, feature_names: list[str], top_k: int = 15) -> list[tuple[str, float]]:
        if not HAS_LIGHTGBM or self.model is None:
            return []
        imps = self.model.feature_importances_
        pairs = sorted(zip(feature_names, [float(v) for v in imps]), key=lambda x: x[1], reverse=True)
        return pairs[:top_k]


class LightGBMQuantileModel(ReturnQuantileModel):
    name = 'lightgbm_quantile'
    algorithm = 'lightgbm_quantile' if HAS_LIGHTGBM else 'hist_gb_quantile'

    def __init__(self, n_estimators: int = 100, learning_rate: float = 0.05, num_leaves: int = 23):
        self.n_estimators = n_estimators
        self.learning_rate = learning_rate
        self.num_leaves = num_leaves
        self.models: dict[str, object] = {}

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> 'LightGBMQuantileModel':
        cat_cols = [c for c in X.columns if c.startswith('cat_')]
        for q_name, alpha in (('q10', 0.10), ('q50', 0.50), ('q90', 0.90)):
            if HAS_LIGHTGBM:
                m = lgb.LGBMRegressor(
                    objective='quantile',
                    alpha=alpha,
                    n_estimators=self.n_estimators,
                    learning_rate=self.learning_rate,
                    num_leaves=self.num_leaves,
                    colsample_bytree=0.8,
                    subsample=0.8,
                    min_child_samples=25,
                    random_state=42,
                    n_jobs=1,
                    verbose=-1,
                )
                m.fit(X, y.astype(float), categorical_feature=cat_cols or 'auto')
            else:
                m = HistGradientBoostingRegressor(
                    loss='quantile', quantile=alpha, max_iter=self.n_estimators, learning_rate=self.learning_rate, random_state=42
                )
                m.fit(X.to_numpy(dtype=float), y.astype(float))
            self.models[q_name] = m
        return self

    def predict_quantiles(self, X: pd.DataFrame) -> dict[str, np.ndarray]:
        inp = X if HAS_LIGHTGBM else X.to_numpy(dtype=float)
        q10 = np.asarray(self.models['q10'].predict(inp), dtype=float)
        q50 = np.asarray(self.models['q50'].predict(inp), dtype=float)
        q90 = np.asarray(self.models['q90'].predict(inp), dtype=float)
        return _enforce_quantile_order(q10, q50, q90)


class RandomForestDirectionModel(DirectionModel):
    name = 'random_forest'
    algorithm = 'random_forest'

    def __init__(self, n_estimators: int = 80, max_depth: int = 8):
        self.clf = RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=max_depth,
            min_samples_leaf=20,
            class_weight='balanced',
            random_state=42,
            n_jobs=1,
        )

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> 'RandomForestDirectionModel':
        self.clf.fit(X.to_numpy(dtype=float), y.astype(int))
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        raw = self.clf.predict_proba(X.to_numpy(dtype=float))
        out = np.zeros((len(X), 3), dtype=float)
        for j, cls_idx in enumerate(self.clf.classes_):
            out[:, int(cls_idx)] = raw[:, j]
        rs = out.sum(axis=1, keepdims=True)
        return np.where(rs > 0, out / np.where(rs > 0, rs, 1.0), 1.0 / 3.0)
