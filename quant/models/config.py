"""Configuration constants for Phase 4 AI Quantitative Prediction Engine."""
from dataclasses import dataclass

# Canonical class ordering for multiclass direction prediction
CLASS_NAMES: tuple[str, ...] = ('DOWN', 'NEUTRAL', 'UP')
CLASS_TO_IDX: dict[str, int] = {'DOWN': 0, 'NEUTRAL': 1, 'UP': 2}
IDX_TO_CLASS: dict[int, str] = {0: 'DOWN', 1: 'NEUTRAL', 2: 'UP'}

# Primary intraday horizons on 5m bars (same IST session)
HORIZONS: dict[str, int] = {'1h': 12, '2h': 24, '3h': 36}
MAX_HORIZON_BARS: int = 36

# Excluded from ML feature inputs (identifiers, raw OHLCV, metadata, constant/high-null)
NON_FEATURE_COLS: frozenset[str] = frozenset({
    'symbol', 'sector', 'timeframe', 'timestamp_utc', 'feature_version',
    'open', 'high', 'low', 'close', 'volume',
    'future_return', 'future_norm_return', 'future_realized_vol',
    'direction_class', 'label_status', 'label_version', 'horizon', 'horizon_bars',
    'neutral_threshold',
})


@dataclass(frozen=True)
class IntradayCostConfig:
    """Realistic NSE equity intraday (MIS) round-trip cost assumptions (configurable)."""
    brokerage_pct_per_leg: float = 0.0003   # 0.03% (capped at Rs 20/order on Zerodha; % proxy)
    stt_sell_pct: float = 0.00025           # 0.025% on sell leg
    exchange_txn_pct_per_leg: float = 0.0000325
    sebi_pct_per_leg: float = 0.000001
    stamp_duty_buy_pct: float = 0.00003
    gst_rate: float = 0.18                  # 18% on brokerage + exchange + sebi
    slippage_pct_per_leg: float = 0.0002    # 2 bps per leg conservative assumption

    def round_trip_cost_pct(self) -> float:
        buy_fee = self.brokerage_pct_per_leg + self.exchange_txn_pct_per_leg + self.sebi_pct_per_leg
        sell_fee = buy_fee
        gst = (buy_fee + sell_fee) * self.gst_rate
        return (
            buy_fee + sell_fee + gst
            + self.stt_sell_pct + self.stamp_duty_buy_pct
            + 2.0 * self.slippage_pct_per_leg
        )


@dataclass(frozen=True)
class NoTradeConfig:
    """Configurable initial research thresholds for the NO-TRADE uncertainty engine."""
    min_direction_prob: float = 0.55        # Candidate requires P(UP) or P(DOWN) >= 55%
    min_prob_margin: float = 0.08           # Gap between top-1 and top-2 probabilities
    safety_cost_multiplier: float = 1.5     # |Q50| must exceed round_trip_cost * multiplier
    max_interval_width_pct: float = 0.06    # Q90 - Q10 > 6% intraday -> too uncertain
    require_valid_data: bool = True
