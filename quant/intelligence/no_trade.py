"""
Advanced NO-TRADE Intelligence Engine (Phase 5).
Separates directional edge, statistical reliability, economic attractiveness,
and operational readiness using explicit reason codes.
"""
from typing import Any
from quant.intelligence.config import IntelligenceConfig


class AdvancedNoTradeEngine:
    def __init__(self, config: IntelligenceConfig | None = None):
        self.config = config or IntelligenceConfig()

    def evaluate(
        self,
        prob_down: float,
        prob_neutral: float,
        prob_up: float,
        q10_return: float,
        q50_return: float,
        q90_return: float,
        round_trip_cost_pct: float,
        agreement_score: float,
        quality_score: float,
        data_quality_status: str = 'VALID',
        health_status: str = 'INSUFFICIENT_DATA',
        trading_days_history: int = 5,
        regime: str = 'TRANSITION',
        has_sufficient_features: bool = True,
    ) -> dict[str, Any]:
        reasons: list[str] = []

        if data_quality_status not in ('VALID', 'OK', 'DELAYED'):
            reasons.append('STALE_MARKET_DATA')
        if not has_sufficient_features:
            reasons.append('INSUFFICIENT_FEATURES')
        if health_status in ('DEGRADED', 'SUSPENDED'):
            reasons.append('MODEL_DRIFT')
        if trading_days_history < self.config.min_trading_days_evidence:
            reasons.append('INSUFFICIENT_HISTORICAL_EVIDENCE')

        interval_width = max(0.0, q90_return - q10_return)
        if interval_width > self.config.max_interval_width_pct:
            reasons.append('HIGH_FORECAST_UNCERTAINTY')

        if agreement_score < self.config.min_agreement_score:
            reasons.append('MODEL_DISAGREEMENT')

        min_edge = round_trip_cost_pct * self.config.safety_cost_multiplier
        if abs(q50_return) < min_edge:
            reasons.append('LOW_EXPECTED_NET_RETURN')

        top_dir = max(prob_up, prob_down)
        probs_sorted = sorted([prob_down, prob_neutral, prob_up], reverse=True)
        if top_dir < self.config.min_direction_prob or (probs_sorted[0] - probs_sorted[1]) < self.config.min_prob_margin:
            reasons.append('LOW_DIRECTIONAL_EDGE')

        if regime == 'TRANSITION' and quality_score < self.config.min_quality_score:
            reasons.append('POOR_REGIME_RELIABILITY')

        directionally_promising = (top_dir >= self.config.min_direction_prob and (probs_sorted[0] - probs_sorted[1]) >= self.config.min_prob_margin)
        economically_attractive = abs(q50_return) >= min_edge
        statistically_reliable = (
            trading_days_history >= self.config.min_trading_days_evidence
            and agreement_score >= self.config.min_agreement_score
            and health_status not in ('DEGRADED', 'SUSPENDED')
        )

        if not reasons:
            if prob_up > prob_down and q50_return > 0:
                status = 'UP_CANDIDATE'
            elif prob_down > prob_up and q50_return < 0:
                status = 'DOWN_CANDIDATE'
            else:
                status = 'NO_TRADE'
                reasons.append('LOW_DIRECTIONAL_EDGE')
        else:
            status = 'NO_TRADE'

        return {
            'decision_status': status,
            'reason_codes': reasons,
            'primary_reason': reasons[0] if reasons else None,
            'flags': {
                'directionally_promising': bool(directionally_promising),
                'statistically_reliable': bool(statistically_reliable),
                'economically_attractive': bool(economically_attractive),
                'eligible_for_research': bool(status in ('UP_CANDIDATE', 'DOWN_CANDIDATE')),
            },
        }
