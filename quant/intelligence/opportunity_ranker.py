"""
Cost-Aware Opportunity Ranking Engine (Phase 5).
Ranks Nifty 50 stocks using gross vs. net estimated return after NSE intraday costs,
prediction quality, model agreement, and NO-TRADE gating.
"""
from typing import Any
from quant.models.config import IntradayCostConfig


class OpportunityRanker:
    def __init__(self, cost_config: IntradayCostConfig | None = None):
        self.cost_config = cost_config or IntradayCostConfig()
        self.round_trip_cost_pct = self.cost_config.round_trip_cost_pct()

    def rank(self, records: list[dict[str, Any]]) -> dict[str, Any]:
        """
        Enrich each record with cost & net return fields and return sorted ranked lists.
        Never assumes Q50 is a guaranteed achievable exit price.
        """
        enriched: list[dict[str, Any]] = []
        for r in records:
            q50 = float(r.get('q50_return', 0.0))
            gross = abs(q50)
            net_est = gross - self.round_trip_cost_pct
            qscore = float(r.get('quality_score', 0.0))
            agree = float(r.get('agreement_score', 0.0))
            unc = max(0.0, float(r.get('q90_return', 0.0)) - float(r.get('q10_return', 0.0)))

            # Composite ranking score (higher = stronger research candidate; NOT profit probability)
            unc_penalty = min(1.0, unc / 0.06) * 20.0
            rank_score = (qscore * 0.55) + (agree * 100.0 * 0.20) + (max(-0.01, net_est) * 2500.0) - unc_penalty

            item = dict(r)
            item['estimated_cost_pct'] = round(self.round_trip_cost_pct, 6)
            item['gross_return_est_pct'] = round(q50, 6)
            item['net_return_est_pct'] = round(net_est if q50 >= 0 else -net_est, 6)
            item['abs_net_edge_pct'] = round(net_est, 6)
            item['ranking_score'] = round(float(rank_score), 2)
            enriched.append(item)

        enriched.sort(key=lambda x: x['ranking_score'], reverse=True)
        for idx, item in enumerate(enriched, start=1):
            item['rank'] = idx

        bullish = [x for x in enriched if x.get('decision_status') == 'UP_CANDIDATE']
        bearish = [x for x in enriched if x.get('decision_status') == 'DOWN_CANDIDATE']
        no_trade = [x for x in enriched if x.get('decision_status') == 'NO_TRADE']
        lowest_unc = sorted(enriched, key=lambda x: max(0.0, float(x.get('q90_return', 0)) - float(x.get('q10_return', 0))))[:10]
        highest_quality = sorted(enriched, key=lambda x: float(x.get('quality_score', 0)), reverse=True)[:10]

        return {
            'all_ranked': enriched,
            'bullish_candidates': bullish,
            'bearish_candidates': bearish,
            'no_trade': no_trade,
            'lowest_uncertainty': lowest_unc,
            'highest_quality': highest_quality,
            'round_trip_cost_pct': round(self.round_trip_cost_pct, 6),
        }
