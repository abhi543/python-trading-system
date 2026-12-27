"""
Multi-Factor Analysis Engine (Phase 9).
Reads existing Phase 3 feature columns (zero duplicate TA calculation) and normalizes
each factor into a transparent score in [-1.0, +1.0] (positive=bullish, negative=bearish).
Never claims institutional order flow directly from ordinary OHLCV data.
"""
from typing import Any
import numpy as np


def _get(row: dict[str, Any], key: str, default: float = np.nan) -> float:
    val = row.get(key, default)
    try:
        f = float(val)
        return f if np.isfinite(f) else default
    except Exception:
        return default


def _clip(v: float) -> float:
    return float(np.clip(v, -1.0, 1.0))


def score_factors(row: dict[str, Any]) -> dict[str, Any]:
    """Compute normalized factor scores in [-1, +1] plus missing-factor tracking."""
    scores: dict[str, float | None] = {}
    missing: list[str] = []

    # 1. Trend (EMA distances)
    t_vals = []
    for k in ('dist_ema_9', 'dist_ema_20', 'dist_ema_50'):
        v = _get(row, k)
        if np.isfinite(v):
            t_vals.append(_clip(v / 0.01))
    if t_vals:
        scores['trend'] = round(float(np.mean(t_vals)), 3)
    else:
        scores['trend'] = None
        missing.append('trend')

    # 2. Momentum (RSI + MACD hist)
    m_vals = []
    rsi = _get(row, 'rsi_14')
    if np.isfinite(rsi):
        m_vals.append(_clip((rsi - 50.0) / 25.0))
    macd_h = _get(row, 'macd_hist')
    if np.isfinite(macd_h):
        m_vals.append(_clip(macd_h * 100.0))
    if m_vals:
        scores['momentum'] = round(float(np.mean(m_vals)), 3)
    else:
        scores['momentum'] = None
        missing.append('momentum')

    # 3. Volume confirmation (relative volume signed by 1-bar return; NOT institutional order flow)
    rvol = _get(row, 'rvol_20')
    ret1 = _get(row, 'ret_1')
    vwap_d = _get(row, 'dist_vwap')
    v_vals = []
    if np.isfinite(rvol) and np.isfinite(ret1):
        strength = min(1.5, max(0.0, rvol - 0.8)) / 1.5
        v_vals.append(_clip(np.sign(ret1) * strength))
    if np.isfinite(vwap_d):
        v_vals.append(_clip(vwap_d / 0.008))
    if v_vals:
        scores['volume'] = round(float(np.mean(v_vals)), 3)
    else:
        scores['volume'] = None
        missing.append('volume')

    # 4. Price action (close location in candle + range)
    clv = _get(row, 'close_location')
    if np.isfinite(clv):
        scores['price_action'] = round(_clip((clv - 0.5) * 2.0), 3)
    else:
        scores['price_action'] = None
        missing.append('price_action')

    # 5. Relative strength (vs Nifty / cross-sectional rank)
    xs_r = _get(row, 'xs_ret_1_rank')
    if np.isfinite(xs_r):
        scores['relative_strength'] = round(_clip((xs_r - 0.5) * 2.0), 3)
    else:
        scores['relative_strength'] = None
        missing.append('relative_strength')

    # 6. Multi-timeframe alignment (completed 1h context only)
    htf_rsi = _get(row, 'htf1h_rsi_14')
    if np.isfinite(htf_rsi):
        scores['mtf_alignment'] = round(_clip((htf_rsi - 50.0) / 25.0), 3)
    else:
        scores['mtf_alignment'] = None
        missing.append('mtf_alignment')

    # 7. Volatility suitability (0..1 context modifier stored separately)
    atr_pct = _get(row, 'atr_pct_14')
    if np.isfinite(atr_pct):
        scores['volatility_atr_pct'] = round(atr_pct, 6)
    else:
        scores['volatility_atr_pct'] = None

    return {'scores': scores, 'missing_factors': missing}
