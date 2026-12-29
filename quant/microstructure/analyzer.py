"""
Liquidity, Order-Book (when L2 supplied), Volume Profile, VWAP & Entry Quality (Phase 23).

Every inferred metric is explicitly tagged `PROXY_OHLCV`; unavailable feeds return `UNAVAILABLE`.
"""
from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd


def compute_order_book_imbalance(
    bid_quantities: list[float] | None,
    ask_quantities: list[float] | None,
) -> dict[str, Any]:
    """OBI = (BidQty - AskQty) / (BidQty + AskQty). Returns UNAVAILABLE when L2 missing."""
    if not bid_quantities or not ask_quantities:
        return {
            'status': 'UNAVAILABLE',
            'imbalance': None,
            'bid_depth': None,
            'ask_depth': None,
            'note': 'Level 2 order-book depth not provided by Yahoo Finance.',
        }
    def _safe_depth(vals: list[float] | None) -> float:
        total = 0.0
        for q in vals or []:
            if q is None:
                continue
            try:
                fq = float(q)
            except (TypeError, ValueError):
                continue
            if np.isfinite(fq) and fq > 0:
                total += fq
        return total

    bq = _safe_depth(bid_quantities)
    aq = _safe_depth(ask_quantities)
    denom = bq + aq
    obi = ((bq - aq) / denom) if denom > 0 else 0.0
    return {
        'status': 'MEASURED_L2',
        'imbalance': round(obi, 4),
        'bid_depth': round(bq, 2),
        'ask_depth': round(aq, 2),
        'note': 'Displayed depth is NOT guaranteed executable liquidity.',
    }


def classify_liquidity(
    *,
    avg_traded_value_inr: float | None,
    rvol: float | None = None,
    order_value_inr: float = 5000.0,
) -> dict[str, Any]:
    """Classify stock liquidity honestly against proposed order size."""
    if avg_traded_value_inr is None or not np.isfinite(avg_traded_value_inr) or avg_traded_value_inr <= 0:
        return {'classification': 'INSUFFICIENT_DATA', 'score': 0.0, 'participation_pct': None}

    part_pct = (order_value_inr / avg_traded_value_inr) * 100.0
    # 5-minute average traded value thresholds (INR)
    if avg_traded_value_inr >= 50_000_000:  # >= Rs 5 Cr per 5m bar
        cls, base = 'HIGH_LIQUIDITY', 90.0
    elif avg_traded_value_inr >= 10_000_000:  # >= Rs 1 Cr per 5m bar
        cls, base = 'NORMAL_LIQUIDITY', 72.0
    elif avg_traded_value_inr >= 2_000_000:   # >= Rs 20L per 5m bar
        cls, base = 'LOW_LIQUIDITY', 45.0
    else:
        cls, base = 'CRITICALLY_LOW_LIQUIDITY', 20.0

    if rvol is not None and np.isfinite(rvol):
        if rvol >= 1.3:
            base = min(100.0, base + 5.0)
        elif rvol < 0.6:
            base = max(0.0, base - 10.0)
    if part_pct > 2.0:
        base = max(0.0, base - 25.0)
        if cls != 'CRITICALLY_LOW_LIQUIDITY':
            cls = 'LOW_LIQUIDITY'

    return {
        'classification': cls,
        'score': round(base, 1),
        'avg_traded_value_5m_inr': round(avg_traded_value_inr, 2),
        'participation_pct': round(part_pct, 5),
    }


def compute_volume_profile(df: pd.DataFrame, bins: int = 20) -> dict[str, Any]:
    """Bar-based intraday Volume Profile (POC, VAH, VAL). Clearly labeled PROXY_OHLCV."""
    if df is None or df.empty or not {'high', 'low', 'close', 'volume'}.issubset(df.columns):
        return {'status': 'INSUFFICIENT_DATA', 'poc': None, 'vah': None, 'val': None}

    tp = ((df['high'].astype(float) + df['low'].astype(float) + df['close'].astype(float)) / 3.0).to_numpy()
    vol = np.maximum(0.0, df['volume'].astype(float).to_numpy())
    valid = np.isfinite(tp) & np.isfinite(vol)
    tp = tp[valid]
    vol = vol[valid]
    if len(tp) < 3 or vol.sum() <= 0:
        return {'status': 'INSUFFICIENT_DATA', 'poc': None, 'vah': None, 'val': None}

    lo, hi = float(np.min(tp)), float(np.max(tp))
    if hi <= lo:
        return {'status': 'PROXY_OHLCV', 'poc': round(lo, 2), 'vah': round(lo, 2), 'val': round(lo, 2)}

    hist, edges = np.histogram(tp, bins=bins, range=(lo, hi), weights=vol)
    centers = 0.5 * (edges[:-1] + edges[1:])
    poc_idx = int(np.argmax(hist))
    total_vol = float(hist.sum())

    # 70% Value Area expanding from POC
    acc = float(hist[poc_idx])
    left = right = poc_idx
    while acc / total_vol < 0.70 and (left > 0 or right < len(hist) - 1):
        lv = hist[left - 1] if left > 0 else -1.0
        rv = hist[right + 1] if right < len(hist) - 1 else -1.0
        if rv >= lv and right < len(hist) - 1:
            right += 1
            acc += float(hist[right])
        elif left > 0:
            left -= 1
            acc += float(hist[left])
        else:
            break

    return {
        'status': 'PROXY_OHLCV',
        'poc': round(float(centers[poc_idx]), 2),
        'vah': round(float(edges[right + 1]), 2),
        'val': round(float(edges[left]), 2),
        'note': 'Bar-based approximation — NOT guaranteed support/resistance or tick profile.',
    }


def estimate_pressure_proxy(df: pd.DataFrame) -> dict[str, Any]:
    """
    Candle Close-Location-Value (CLV) buying/selling pressure proxy.
    Strictly labeled `PROXY_OHLCV` (never claims true trade-side order flow).
    """
    if df is None or df.empty:
        return {'status': 'UNAVAILABLE', 'buy_pressure_pct': None, 'sell_pressure_pct': None}
    recent = df.tail(12)
    h = recent['high'].astype(float).to_numpy()
    l = recent['low'].astype(float).to_numpy()
    c = recent['close'].astype(float).to_numpy()
    v = np.maximum(0.0, recent['volume'].astype(float).to_numpy())
    rng = np.maximum(h - l, 1e-9)
    clv = np.clip((c - l) / rng, 0.0, 1.0)
    tot_v = float(v.sum())
    if tot_v <= 0:
        return {'status': 'UNAVAILABLE', 'buy_pressure_pct': None, 'sell_pressure_pct': None}
    buy_share = float((clv * v).sum() / tot_v)
    return {
        'status': 'PROXY_OHLCV',
        'buy_pressure_pct': round(buy_share * 100.0, 1),
        'sell_pressure_pct': round((1.0 - buy_share) * 100.0, 1),
        'buy_sell_ratio': round(buy_share / max(1.0 - buy_share, 0.01), 3),
        'note': 'Candle close-location proxy — NOT verified aggressive buy/sell prints.',
    }


def evaluate_entry_quality(
    *,
    liquidity: dict[str, Any],
    vwap_dist_pct: float | None = None,
    rvol: float | None = None,
    order_book: dict[str, Any] | None = None,
) -> dict[str, Any]:
    liq_score = float(liquidity.get('score', 0.0) or 0.0)
    part_score = 50.0
    if rvol is not None and np.isfinite(rvol):
        part_score = round(min(100.0, max(20.0, rvol * 45.0)), 1)
    exec_score = round(max(0.0, liq_score - (10.0 if (vwap_dist_pct is not None and abs(vwap_dist_pct) > 1.5) else 0.0)), 1)
    data_conf = 60.0 if (order_book and order_book.get('status') == 'MEASURED_L2') else 45.0
    entry_q = round(0.45 * liq_score + 0.30 * exec_score + 0.25 * part_score, 1)

    if liquidity.get('classification') == 'INSUFFICIENT_DATA':
        outcome, rec = 'INSUFFICIENT_DATA', 'INSUFFICIENT_DATA'
    elif liquidity.get('classification') == 'CRITICALLY_LOW_LIQUIDITY':
        outcome, rec = 'REJECT', 'EXECUTION_NOT_RECOMMENDED'
    elif entry_q >= 75.0:
        outcome, rec = 'HIGH_QUALITY', 'USE_LIMIT_ORDER'
    elif entry_q >= 55.0:
        outcome, rec = 'ACCEPTABLE', 'USE_LIMIT_ORDER'
    else:
        outcome, rec = 'LOW_QUALITY', 'WAIT_FOR_BETTER_LIQUIDITY'

    return {
        'outcome': outcome,
        'execution_recommendation': rec,
        'ENTRY_QUALITY_SCORE': entry_q,
        'LIQUIDITY_SCORE': liq_score,
        'EXECUTION_QUALITY_SCORE': exec_score,
        'MARKET_PARTICIPATION_SCORE': part_score,
        'DATA_CONFIDENCE_SCORE': data_conf,
        'risk_engine_override': False,
    }
