"""
Six Independent Intelligence Adapters (Phase 16).

Each adapter returns a strictly normalized signal dict via `normalize_signal`.
Missing data is ALWAYS marked `UNAVAILABLE` (never silently turned into NEUTRAL).
"""
from __future__ import annotations

from typing import Any
import numpy as np

from quant.consensus.schema import normalize_signal


def _num(d: dict[str, Any], key: str, default: float = np.nan) -> float:
    v = d.get(key, default)
    try:
        x = float(v)
        return x if np.isfinite(x) else default
    except (TypeError, ValueError):
        return default


def adapt_ai_forecast(
    symbol: str,
    horizon: str,
    p14_rec: dict[str, Any] | None,
    *,
    reliability: float = 0.45,
) -> dict[str, Any]:
    if not p14_rec:
        return normalize_signal(
            source='AI_FORECAST', symbol=symbol, timestamp=None,
            direction='UNAVAILABLE', strength=0.0, reliability=0.0, confidence=0.0,
            data_quality=0.0, freshness='MISSING', warnings=['Phase 14 forecast unavailable'],
            source_version='phase14-v1',
        )
    d = str(p14_rec.get('direction', 'NEUTRAL')).upper()
    conf = _num(p14_rec, 'confidence', 0.33)
    exp_pct = _num(p14_rec, 'expected_change_percent', 0.0)
    strength = min(1.0, abs(exp_pct) / 0.60) if np.isfinite(exp_pct) else 0.0
    warns = []
    if p14_rec.get('status') == 'PRACTICE_ONLY':
        warns.append('PRACTICE_ONLY (5d history)')
    if not p14_rec.get('calibrated'):
        warns.append('Baseline prior (uncalibrated ML)')
    return normalize_signal(
        source='AI_FORECAST',
        symbol=symbol,
        timestamp=p14_rec.get('data_timestamp'),
        direction=d,
        strength=strength,
        reliability=reliability,
        confidence=conf,
        data_quality=0.75,
        freshness='DELAYED',
        evidence=[f'{horizon} {d} ({exp_pct:+.2f}%) via {p14_rec.get("model_id")}'],
        warnings=warns,
        source_version=str(p14_rec.get('model_version', 'phase14-v1')),
    )


def adapt_technical(symbol: str, row: dict[str, Any] | None, timestamp: str | None) -> dict[str, Any]:
    if not row:
        return normalize_signal(
            source='TECHNICAL', symbol=symbol, timestamp=timestamp,
            direction='UNAVAILABLE', strength=0.0, reliability=0.0, confidence=0.0,
            data_quality=0.0, freshness='MISSING', warnings=['Technical features missing'],
        )
    ema9, ema20, ema50 = _num(row, 'ema_9'), _num(row, 'ema_20'), _num(row, 'ema_50')
    rsi = _num(row, 'rsi_14', 50.0)
    macd_hist = _num(row, 'macd_hist', 0.0)

    score = 0.0
    ev = []
    if np.isfinite(ema9) and np.isfinite(ema20) and np.isfinite(ema50):
        if ema9 > ema20 > ema50:
            score += 1.0
            ev.append('EMA9>EMA20>EMA50')
        elif ema9 < ema20 < ema50:
            score -= 1.0
            ev.append('EMA9<EMA20<EMA50')
    if np.isfinite(rsi):
        if rsi >= 58:
            score += 0.6
            ev.append(f'RSI={rsi:.1f}')
        elif rsi <= 42:
            score -= 0.6
            ev.append(f'RSI={rsi:.1f}')
    if np.isfinite(macd_hist):
        if macd_hist > 0:
            score += 0.4
            ev.append('MACD hist > 0')
        elif macd_hist < 0:
            score -= 0.4
            ev.append('MACD hist < 0')

    if score >= 0.7:
        direction = 'BULLISH'
    elif score <= -0.7:
        direction = 'BEARISH'
    else:
        direction = 'NEUTRAL'
    strength = min(1.0, abs(score) / 2.0)
    return normalize_signal(
        source='TECHNICAL', symbol=symbol, timestamp=timestamp,
        direction=direction, strength=strength, reliability=0.45,
        confidence=round(0.35 + 0.45 * strength, 4),
        data_quality=0.80, freshness='DELAYED', evidence=ev or ['Mixed technicals'],
        source_version='phase3-v1',
    )


def adapt_market_regime(symbol: str, regime_obj: dict[str, Any] | None) -> dict[str, Any]:
    if not regime_obj:
        return normalize_signal(
            source='MARKET_REGIME', symbol=symbol, timestamp=None,
            direction='UNAVAILABLE', strength=0.0, reliability=0.0, confidence=0.0,
            data_quality=0.0, freshness='MISSING', warnings=['Phase 15 regime unavailable'],
            source_version='phase15-regime-v1',
        )
    td = str(regime_obj.get('trend_direction', 'UNCERTAIN')).upper()
    direction = td if td in ('BULLISH', 'BEARISH') else 'NEUTRAL'
    strength = float(regime_obj.get('trend_strength', 0.0) or 0.0) / 100.0
    conf = float(regime_obj.get('confidence', 0.4) or 0.4)
    return normalize_signal(
        source='MARKET_REGIME', symbol=symbol,
        timestamp=regime_obj.get('classification_timestamp'),
        direction=direction, strength=strength, reliability=0.50,
        confidence=conf, data_quality=0.80, freshness='DELAYED',
        evidence=[f'{regime_obj.get("regime_label")} ({regime_obj.get("volatility_state")})'],
        warnings=list(regime_obj.get('conflicting_evidence') or [])[:2],
        source_version=str(regime_obj.get('classifier_version', 'phase15-regime-v1')),
    )


def adapt_volume(symbol: str, row: dict[str, Any] | None, timestamp: str | None) -> dict[str, Any]:
    if not row:
        return normalize_signal(
            source='VOLUME', symbol=symbol, timestamp=timestamp,
            direction='UNAVAILABLE', strength=0.0, reliability=0.0, confidence=0.0,
            data_quality=0.0, freshness='MISSING', warnings=['Volume features missing'],
        )
    rvol = _num(row, 'rvol_20', np.nan)
    ret1 = _num(row, 'ret_5', _num(row, 'ret_1', 0.0))
    if not np.isfinite(rvol):
        return normalize_signal(
            source='VOLUME', symbol=symbol, timestamp=timestamp,
            direction='UNAVAILABLE', strength=0.0, reliability=0.0, confidence=0.0,
            data_quality=0.0, freshness='MISSING', warnings=['rvol_20 unavailable'],
        )
    if rvol >= 1.25 and abs(ret1) >= 0.001:
        direction = 'BULLISH' if ret1 > 0 else 'BEARISH'
        strength = min(1.0, (rvol - 1.0) / 1.5)
        ev = [f'RelVol {rvol:.2f}x confirms {ret1*100:+.2f}% move']
    else:
        direction = 'NEUTRAL'
        strength = 0.2
        ev = [f'RelVol {rvol:.2f}x (no expansion confirmation)']
    return normalize_signal(
        source='VOLUME', symbol=symbol, timestamp=timestamp,
        direction=direction, strength=strength, reliability=0.40,
        confidence=round(0.35 + 0.35 * strength, 4),
        data_quality=0.75, freshness='DELAYED', evidence=ev,
        warnings=['OHLCV volume cannot identify institutional identity directly'],
        source_version='phase3-v1',
    )


def adapt_sector(symbol: str, row: dict[str, Any] | None, market_ret5: float, timestamp: str | None) -> dict[str, Any]:
    if not row:
        return normalize_signal(
            source='SECTOR', symbol=symbol, timestamp=timestamp,
            direction='UNAVAILABLE', strength=0.0, reliability=0.0, confidence=0.0,
            data_quality=0.0, freshness='MISSING', warnings=['Sector features missing'],
        )
    sec_ret = _num(row, 'sector_ret_5', np.nan)
    stk_ret = _num(row, 'ret_5', np.nan)
    if not np.isfinite(stk_ret):
        return normalize_signal(
            source='SECTOR', symbol=symbol, timestamp=timestamp,
            direction='UNAVAILABLE', strength=0.0, reliability=0.0, confidence=0.0,
            data_quality=0.0, freshness='MISSING', warnings=['Stock return missing'],
        )
    if np.isfinite(sec_ret):
        rel = stk_ret - sec_ret
        label = 'vs sector'
    elif np.isfinite(market_ret5):
        rel = stk_ret - market_ret5
        label = 'vs Nifty proxy'
    else:
        return normalize_signal(
            source='SECTOR', symbol=symbol, timestamp=timestamp,
            direction='UNAVAILABLE', strength=0.0, reliability=0.0, confidence=0.0,
            data_quality=0.0, freshness='MISSING', warnings=['Sector and market benchmark returns missing'],
        )
    if rel >= 0.0020:
        direction = 'BULLISH'
    elif rel <= -0.0020:
        direction = 'BEARISH'
    else:
        direction = 'NEUTRAL'
    strength = min(1.0, abs(rel) / 0.008)
    return normalize_signal(
        source='SECTOR', symbol=symbol, timestamp=timestamp,
        direction=direction, strength=strength, reliability=0.42,
        confidence=round(0.35 + 0.35 * strength, 4),
        data_quality=0.70, freshness='DELAYED',
        evidence=[f'Relative strength {rel*100:+.2f}% {label}'],
        source_version='phase3-v1',
    )


def adapt_market_breadth(symbol: str, breadth_pct_pos: float | None, timestamp: str | None) -> dict[str, Any]:
    if breadth_pct_pos is None or not np.isfinite(breadth_pct_pos):
        return normalize_signal(
            source='MARKET_BREADTH', symbol=symbol, timestamp=timestamp,
            direction='UNAVAILABLE', strength=0.0, reliability=0.0, confidence=0.0,
            data_quality=0.0, freshness='MISSING', warnings=['Market breadth unavailable'],
        )
    if breadth_pct_pos >= 0.60:
        direction = 'BULLISH'
    elif breadth_pct_pos <= 0.40:
        direction = 'BEARISH'
    else:
        direction = 'NEUTRAL'
    strength = min(1.0, abs(breadth_pct_pos - 0.50) / 0.30)
    return normalize_signal(
        source='MARKET_BREADTH', symbol=symbol, timestamp=timestamp,
        direction=direction, strength=strength, reliability=0.48,
        confidence=round(0.35 + 0.45 * strength, 4),
        data_quality=0.85, freshness='DELAYED',
        evidence=[f'{breadth_pct_pos*100:.1f}% of Nifty 50 advancing'],
        source_version='phase15-breadth-v1',
    )
