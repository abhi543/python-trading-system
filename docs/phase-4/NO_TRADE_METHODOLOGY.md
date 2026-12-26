# NO-TRADE Methodology — Phase 4

## Purpose

[no_trade.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/models/no_trade.py) separates raw statistical forecasting from research signal classification. The system is **never forced** to output a directional candidate when uncertainty is high or expected movement fails to clear trading costs.

## Decision Statuses

| Status | Meaning |
|---|---|
| `UP_CANDIDATE` | `P(UP) ≥ 0.55`, beats `P(DOWN)`, clear margin, `Q50 > 0`, clears cost safety margin |
| `DOWN_CANDIDATE` | `P(DOWN) ≥ 0.55`, beats `P(UP)`, clear margin, `Q50 < 0`, clears cost safety margin |
| `NO_TRADE` | Uncertainty too high, probabilities too close, conflict with `Q50`, or edge below cost margin |
| `INSUFFICIENT_DATA` | Input data quality status not in `('VALID', 'DELAYED', 'OK')` |
| `MODEL_UNAVAILABLE` | No loaded model bundle for requested horizon |

## Default Thresholds (`NoTradeConfig` — Research Starting Values)

| Parameter | Value | Description |
|---|---:|---|
| `min_direction_prob` | `0.55` | Minimum top directional probability |
| `min_prob_margin` | `0.08` | Minimum gap between top-1 and top-2 probabilities |
| `safety_cost_multiplier` | `1.5` | `|Q50|` must exceed `round_trip_cost × 1.5` |
| `max_interval_width_pct` | `0.06` | Reject if `Q90 - Q10 > 6%` intraday |
| `require_valid_data` | `True` | Reject stale/invalid inputs |

## Realistic NSE Intraday Cost Model (`IntradayCostConfig`)

| Component | Assumption |
|---|---:|
| Brokerage | `0.03%` per leg (proxy for Zerodha MIS cap) |
| STT (sell leg) | `0.025%` |
| Exchange txn charges | `0.00325%` per leg |
| SEBI charges | `0.0001%` per leg |
| Stamp duty (buy leg) | `0.003%` |
| GST | `18%` on brokerage + exchange + SEBI |
| Slippage | `0.02%` (2 bps) per leg |

> Output statuses are **research classifications only**, never automatic trade execution instructions.
