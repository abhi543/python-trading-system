"""NO-TRADE uncertainty and decision-quality engine (research classification only)."""
import math
from typing import Optional

from quant.models.config import IntradayCostConfig, NoTradeConfig


class NoTradeEngine:
    def __init__(
        self,
        config: Optional[NoTradeConfig] = None,
        cost_config: Optional[IntradayCostConfig] = None,
    ):
        self.config = config or NoTradeConfig()
        self.cost_config = cost_config or IntradayCostConfig()
        self.round_trip_cost = self.cost_config.round_trip_cost_pct()

    def evaluate(
        self,
        prob_down: float,
        prob_neutral: float,
        prob_up: float,
        q10_return: float,
        q50_return: float,
        q90_return: float,
        data_quality_status: str = 'VALID',
        model_available: bool = True,
    ) -> tuple[str, Optional[str]]:
        if not model_available:
            return 'MODEL_UNAVAILABLE', 'No approved model loaded for this horizon'
        if self.config.require_valid_data and data_quality_status not in ('VALID', 'DELAYED', 'OK'):
            return 'INSUFFICIENT_DATA', f'Input data quality status is {data_quality_status}'

        if not (math.isfinite(q10_return) and math.isfinite(q50_return) and math.isfinite(q90_return)):
            return 'NO_TRADE', 'Invalid non-finite return quantile forecast'

        interval_width = max(0.0, q90_return - q10_return)
        if interval_width > self.config.max_interval_width_pct:
            return 'NO_TRADE', f'Prediction interval too wide ({interval_width * 100:.2f}%)'

        min_edge = self.round_trip_cost * self.config.safety_cost_multiplier
        if abs(q50_return) < min_edge:
            return 'NO_TRADE', f'Expected return ({q50_return * 100:+.2f}%) below cost + safety margin ({min_edge * 100:.2f}%)'

        probs_sorted = sorted([prob_down, prob_neutral, prob_up], reverse=True)
        if (probs_sorted[0] - probs_sorted[1]) < self.config.min_prob_margin:
            return 'NO_TRADE', 'Direction probabilities too close'

        if prob_up >= self.config.min_direction_prob and prob_up > prob_down and q50_return > 0:
            return 'UP_CANDIDATE', None
        if prob_down >= self.config.min_direction_prob and prob_down > prob_up and q50_return < 0:
            return 'DOWN_CANDIDATE', None

        return 'NO_TRADE', 'Probability below threshold or conflicts with median return'
