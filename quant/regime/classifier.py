"""
Explainable Multi-Layer Market & Stock Regime Classifier (Phase 15).

Multiple conditions can coexist simultaneously:
- `trend_direction`: BULLISH | BEARISH | SIDEWAYS | UNCERTAIN
- `regime_label`: STRONG_BULLISH | WEAK_BULLISH | STRONG_BEARISH | WEAK_BEARISH | SIDEWAYS | TRANSITION
- `volatility_state`: HIGH_VOLATILITY | NORMAL_VOLATILITY | LOW_VOLATILITY
- `volatility_dynamics`: VOLATILITY_EXPANSION | VOLATILITY_CONTRACTION | STABLE
- `momentum_state`: STRONG_BULLISH_MOMENTUM | BULLISH_MOMENTUM | NEUTRAL_MOMENTUM | BEARISH_MOMENTUM | STRONG_BEARISH_MOMENTUM

Strictly backward-looking features only (zero look-ahead bias).
"""
from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd

CLASSIFIER_VERSION = 'phase15-regime-v1'


def _fval(row: dict[str, Any], key: str, default: float = np.nan) -> float:
    v = row.get(key, default)
    try:
        x = float(v)
        return x if np.isfinite(x) else default
    except (TypeError, ValueError):
        return default


def classify_snapshot_regime(
    row: dict[str, Any],
    *,
    symbol: str = 'NIFTY_50',
    market_scope: str = 'STOCK',
    timeframe: str = '5m',
    timestamp_utc: str | None = None,
    data_quality: str = 'DELAYED_5M_YAHOO',
) -> dict[str, Any]:
    """Classify one backward-looking feature snapshot with coexisting tags & evidence."""
    supporting: list[str] = []
    conflicting: list[str] = []

    ema9 = _fval(row, 'ema_9')
    ema20 = _fval(row, 'ema_20')
    ema50 = _fval(row, 'ema_50')
    close = _fval(row, 'close')
    ret_5 = _fval(row, 'ret_5', _fval(row, 'ret_1', 0.0))
    ret_12 = _fval(row, 'ret_12', _fval(row, 'ret_10', np.nan))
    ret_20 = _fval(row, 'ret_20', np.nan)
    rsi = _fval(row, 'rsi_14', 50.0)
    atr_pct = _fval(row, 'atr_pct_14', _fval(row, 'atr_pct', np.nan))
    vol_5 = _fval(row, 'vol_std_5', _fval(row, 'rolling_std_5', np.nan))
    vol_20 = _fval(row, 'vol_std_20', _fval(row, 'rolling_std_20', atr_pct))
    rvol = _fval(row, 'rvol_20', _fval(row, 'relative_volume', np.nan))
    breadth = _fval(row, 'breadth_pct_positive', np.nan)

    # --- 1. Trend scoring ---
    bull_pts = 0.0
    bear_pts = 0.0

    if np.isfinite(close) and np.isfinite(ema20):
        if close > ema20:
            bull_pts += 1.0
            supporting.append('Price above EMA20')
        else:
            bear_pts += 1.0
            supporting.append('Price below EMA20')

    if np.isfinite(ema9) and np.isfinite(ema20) and np.isfinite(ema50):
        if ema9 > ema20 > ema50:
            bull_pts += 1.5
            supporting.append('EMA9 > EMA20 > EMA50 aligned bullish')
        elif ema9 < ema20 < ema50:
            bear_pts += 1.5
            supporting.append('EMA9 < EMA20 < EMA50 aligned bearish')
        else:
            conflicting.append('Moving averages mixed (EMA9/20/50 unaligned)')

    if np.isfinite(ret_5):
        if ret_5 > 0.0020:
            bull_pts += 1.0
            supporting.append(f'5-bar return positive (+{ret_5*100:.2f}%)')
        elif ret_5 < -0.0020:
            bear_pts += 1.0
            supporting.append(f'5-bar return negative ({ret_5*100:.2f}%)')

    if np.isfinite(ret_20):
        if ret_20 > 0.0040:
            bull_pts += 0.8
        elif ret_20 < -0.0040:
            bear_pts += 0.8
        if np.isfinite(ret_5) and abs(ret_5) > 0.0015 and abs(ret_20) > 0.003 and np.sign(ret_5) != np.sign(ret_20):
            conflicting.append('Short-term (5-bar) return opposes 20-bar trend')

    if np.isfinite(breadth) and market_scope == 'MARKET':
        if breadth >= 0.60:
            bull_pts += 1.2
            supporting.append(f'Breadth bullish ({breadth*100:.0f}% advancing)')
        elif breadth <= 0.40:
            bear_pts += 1.2
            supporting.append(f'Breadth bearish ({breadth*100:.0f}% advancing)')
        else:
            conflicting.append(f'Breadth neutral/mixed ({breadth*100:.0f}% advancing)')

    # Determine trend direction & graded regime label
    diff = bull_pts - bear_pts
    total_pts = max(bull_pts + bear_pts, 1.0)
    agreement = abs(diff) / total_pts
    trend_strength = round(min(100.0, (abs(diff) / 4.3) * 100.0), 1)

    if diff >= 2.2:
        trend_direction, regime_label, range_trend = 'BULLISH', 'STRONG_BULLISH', 'TRENDING'
    elif diff >= 0.9:
        trend_direction, regime_label, range_trend = 'BULLISH', 'WEAK_BULLISH', 'TRENDING'
    elif diff <= -2.2:
        trend_direction, regime_label, range_trend = 'BEARISH', 'STRONG_BEARISH', 'TRENDING'
    elif diff <= -0.9:
        trend_direction, regime_label, range_trend = 'BEARISH', 'WEAK_BEARISH', 'TRENDING'
    elif len(conflicting) >= 2:
        trend_direction, regime_label, range_trend = 'UNCERTAIN', 'TRANSITION', 'UNCERTAIN'
    else:
        trend_direction, regime_label, range_trend = 'SIDEWAYS', 'SIDEWAYS', 'RANGE_BOUND'

    # --- 2. Momentum state ---
    if np.isfinite(rsi):
        if rsi >= 65:
            momentum_state = 'STRONG_BULLISH_MOMENTUM'
            if trend_direction == 'BEARISH':
                conflicting.append(f'RSI high ({rsi:.1f}) conflicts with bearish trend')
        elif rsi >= 54:
            momentum_state = 'BULLISH_MOMENTUM'
        elif rsi <= 35:
            momentum_state = 'STRONG_BEARISH_MOMENTUM'
            if trend_direction == 'BULLISH':
                conflicting.append(f'RSI low ({rsi:.1f}) conflicts with bullish trend')
        elif rsi <= 46:
            momentum_state = 'BEARISH_MOMENTUM'
        else:
            momentum_state = 'NEUTRAL_MOMENTUM'
    else:
        momentum_state = 'NEUTRAL_MOMENTUM'

    # --- 3. Coexisting Volatility state & dynamics ---
    if np.isfinite(atr_pct) and atr_pct >= 0.0040:
        volatility_state = 'HIGH_VOLATILITY'
        supporting.append(f'ATR elevated ({atr_pct*100:.2f}%)')
    elif np.isfinite(vol_20) and vol_20 >= 0.0038:
        volatility_state = 'HIGH_VOLATILITY'
        supporting.append(f'Rolling vol elevated ({vol_20*100:.2f}%)')
    elif (np.isfinite(atr_pct) and atr_pct <= 0.0012) or (np.isfinite(vol_20) and vol_20 <= 0.0010):
        volatility_state = 'LOW_VOLATILITY'
        supporting.append('Volatility compressed')
    else:
        volatility_state = 'NORMAL_VOLATILITY'

    if np.isfinite(vol_5) and np.isfinite(vol_20) and vol_20 > 0:
        vr = vol_5 / vol_20
        if vr >= 1.50:
            volatility_dynamics = 'VOLATILITY_EXPANSION'
            supporting.append(f'Short vol expanding ({vr:.2f}x baseline)')
        elif vr <= 0.60:
            volatility_dynamics = 'VOLATILITY_CONTRACTION'
            supporting.append(f'Short vol contracting ({vr:.2f}x baseline)')
        else:
            volatility_dynamics = 'STABLE'
    else:
        volatility_dynamics = 'STABLE'

    if np.isfinite(rvol) and rvol >= 1.5:
        supporting.append(f'Relative volume elevated ({rvol:.2f}x)')

    # Coexisting tags list (e.g. ['STRONG_BULLISH', 'HIGH_VOLATILITY', 'VOLATILITY_EXPANSION'])
    tags = [regime_label]
    if volatility_state in ('HIGH_VOLATILITY', 'LOW_VOLATILITY'):
        tags.append(volatility_state)
    if volatility_dynamics in ('VOLATILITY_EXPANSION', 'VOLATILITY_CONTRACTION'):
        tags.append(volatility_dynamics)

    # Confidence drops when evidence conflicts
    raw_conf = 0.40 + 0.45 * agreement - 0.07 * len(conflicting)
    if regime_label == 'TRANSITION':
        raw_conf = min(raw_conf, 0.45)
    confidence = round(float(np.clip(raw_conf, 0.15, 0.90)), 4)

    return {
        'symbol': symbol,
        'market_scope': market_scope,
        'timeframe': timeframe,
        'classification_timestamp': timestamp_utc,
        'regime_label': regime_label,
        'coexisting_regimes': tags,
        'trend_direction': trend_direction,
        'trend_strength': trend_strength,
        'range_trend_classification': range_trend,
        'volatility_state': volatility_state,
        'volatility_dynamics': volatility_dynamics,
        'momentum_state': momentum_state,
        'confidence': confidence,
        'supporting_evidence': supporting[:6],
        'conflicting_evidence': conflicting[:5],
        'data_quality': data_quality,
        'feature_version': 'v1.0.0',
        'classifier_version': CLASSIFIER_VERSION,
    }


def _direction_from_return(ret: float, thr: float) -> str:
    if not np.isfinite(ret):
        return 'UNCERTAIN'
    if ret > thr:
        return 'BULLISH'
    if ret < -thr:
        return 'BEARISH'
    return 'SIDEWAYS'


def classify_multi_timeframe(df_sym: pd.DataFrame) -> dict[str, Any]:
    """
    Derive strictly backward-looking 5m / 15m / 30m / 1h / daily-proxy directions
    from a single symbol's sorted 5-minute history, surfacing disagreements explicitly.
    """
    if df_sym is None or df_sym.empty or 'close' not in df_sym.columns:
        return {'alignment': 'INSUFFICIENT_DATA', 'timeframes': {}, 'interpretation': 'No valid candles.'}

    closes = pd.to_numeric(df_sym['close'], errors='coerce').dropna().to_numpy(dtype=float)
    n = len(closes)
    if n < 2:
        return {'alignment': 'INSUFFICIENT_DATA', 'timeframes': {}, 'interpretation': 'Insufficient bars.'}

    def _ret_back(bars: int) -> float:
        if n <= bars or closes[-1 - bars] <= 0:
            return np.nan
        return float((closes[-1] - closes[-1 - bars]) / closes[-1 - bars])

    tf_defs = [
        ('5m', 1, 0.0008),
        ('15m', 3, 0.0012),
        ('30m', 6, 0.0018),
        ('1h', 12, 0.0025),
        ('daily_proxy', 75, 0.0040),
    ]
    tf_map: dict[str, Any] = {}
    dirs: list[str] = []
    for label, bars, thr in tf_defs:
        r = _ret_back(bars)
        d = _direction_from_return(r, thr)
        tf_map[label] = {
            'direction': d,
            'lookback_return_pct': round(r * 100.0, 3) if np.isfinite(r) else None,
            'bars_used': bars,
        }
        if d in ('BULLISH', 'BEARISH', 'SIDEWAYS'):
            dirs.append(d)

    bull_c = dirs.count('BULLISH')
    bear_c = dirs.count('BEARISH')
    if bull_c >= 4 and bear_c == 0:
        alignment = 'ALIGNED_BULLISH'
        interp = 'Short-term, intraday, and broader context aligned bullish.'
    elif bear_c >= 4 and bull_c == 0:
        alignment = 'ALIGNED_BEARISH'
        interp = 'Short-term, intraday, and broader context aligned bearish.'
    elif bull_c > 0 and bear_c > 0:
        alignment = 'CONFLICTED'
        st = tf_map['5m']['direction']
        ht = tf_map['1h']['direction']
        interp = f'Short-term {st} conflicts with 1h {ht}; treat trend conviction cautiously.'
    elif dirs:
        alignment = 'MIXED_SIDEWAYS'
        interp = 'No strong multi-timeframe directional consensus.'
    else:
        alignment = 'INSUFFICIENT_DATA'
        interp = 'Insufficient bars for multi-timeframe check.'

    return {
        'alignment': alignment,
        'bullish_count': bull_c,
        'bearish_count': bear_c,
        'timeframes': tf_map,
        'interpretation': interp,
    }
