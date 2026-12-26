"""Modular model interfaces and structured prediction output dataclasses."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from typing import Any, Optional

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ModelPrediction:
    symbol: str
    sector: str
    timestamp_utc: str
    reference_price: float
    horizon: str
    prob_down: float
    prob_neutral: float
    prob_up: float
    predicted_direction: str
    confidence: float
    q10_return: float
    q50_return: float
    q90_return: float
    q10_price: float
    q50_price: float
    q90_price: float
    decision_status: str
    no_trade_reason: Optional[str]
    model_id: str
    model_version: str
    feature_version: str
    data_quality_status: str = 'VALID'

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class DirectionModel(ABC):
    name: str = 'base_direction'
    algorithm: str = 'base'

    @abstractmethod
    def fit(self, X: pd.DataFrame, y: np.ndarray) -> 'DirectionModel':
        raise NotImplementedError

    @abstractmethod
    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        """Returns array of shape (n_samples, 3) for [DOWN, NEUTRAL, UP], summing to 1.0."""
        raise NotImplementedError


class ReturnQuantileModel(ABC):
    name: str = 'base_quantile'
    algorithm: str = 'base'

    @abstractmethod
    def fit(self, X: pd.DataFrame, y: np.ndarray) -> 'ReturnQuantileModel':
        raise NotImplementedError

    @abstractmethod
    def predict_quantiles(self, X: pd.DataFrame) -> dict[str, np.ndarray]:
        """Returns {'q10': arr, 'q50': arr, 'q90': arr} with enforced ordering q10 <= q50 <= q90."""
        raise NotImplementedError
