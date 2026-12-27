"""
10-State Market Regime Adaptive Engine (Phase 8).
Extends Phase 5's 6-state detector with nuanced trend strength, volatility dynamics,
and reversal conditions using strictly backward-looking features.
"""
from typing import Any
import numpy as np
import pandas as pd

REGIMES_V2: tuple[str, ...] = (
    'STRONG_BULLISH', 'WEAK_BULLISH', 'SIDEWAYS',
    'WEAK_BEARISH', 'STRONG_BEARISH',
    'HIGH_VOLATILITY', 'LOW_VOLATILITY',
    'VOLATILITY_EXPANSION', 'VOLATILITY_CONTRACTION',
    'TREND_REVERSAL', 'UNCERTAIN',
)


def detect_regime_v2(df: pd.DataFrame) -> dict[str, Any]:
    """Classify current market snapshot without forcing certainty when evidence is mixed."""
    if df is None or df.empty:
        return {'regime': 'UNCERTAIN', 'confidence': 0.0, 'version': 'regime-v2', 'reason': 'Empty snapshot', 'features': {}}

    def _med(col: str, default: float = np.nan) -> float:
        if col not in df.columns:
            return default
        s = pd.to_numeric(df[col], errors='coerce').replace([np.inf, -np.inf], np.nan).dropna()
        return float(s.median()) if len(s) else default

    pct_pos = _med('breadth_pct_positive', np.nan)
    ret_1 = _med('ret_1', 0.0)
    ret_5 = _med('ret_5', 0.0)
    ret_20 = _med('ret_20', np.nan)
    vol_5 = _med('vol_std_5', np.nan)
    vol_20 = _med('vol_std_20', _med('atr_pct_14', np.nan))
    pct_ema20 = _med('breadth_pct_above_ema20', np.nan)

    if not np.isfinite(pct_pos) and 'ret_1' in df.columns:
        r = pd.to_numeric(df['ret_1'], errors='coerce').dropna()
        pct_pos = float((r > 0).mean()) if len(r) else 0.5

    feats = {
        'pct_positive': round(pct_pos, 4) if np.isfinite(pct_pos) else None,
        'ret_1': round(ret_1, 5) if np.isfinite(ret_1) else None,
        'ret_5': round(ret_5, 5) if np.isfinite(ret_5) else None,
        'vol_5': round(vol_5, 6) if np.isfinite(vol_5) else None,
        'vol_20': round(vol_20, 6) if np.isfinite(vol_20) else None,
        'pct_above_ema20': round(pct_ema20, 4) if np.isfinite(pct_ema20) else None,
    }

    # Volatility expansion / contraction & extremes
    if np.isfinite(vol_5) and np.isfinite(vol_20) and vol_20 > 0:
        ratio = vol_5 / vol_20
        if ratio >= 1.65:
            return {'regime': 'VOLATILITY_EXPANSION', 'confidence': 0.72, 'version': 'regime-v2', 'reason': f'Short vol {ratio:.2f}x rolling baseline', 'features': feats}
        if ratio <= 0.55:
            return {'regime': 'VOLATILITY_CONTRACTION', 'confidence': 0.65, 'version': 'regime-v2', 'reason': f'Short vol compressed ({ratio:.2f}x)', 'features': feats}

    if np.isfinite(vol_20) and vol_20 >= 0.0045:
        return {'regime': 'HIGH_VOLATILITY', 'confidence': 0.74, 'version': 'regime-v2', 'reason': 'Elevated rolling volatility', 'features': feats}
    if np.isfinite(vol_20) and vol_20 <= 0.0008:
        return {'regime': 'LOW_VOLATILITY', 'confidence': 0.66, 'version': 'regime-v2', 'reason': 'Compressed rolling volatility', 'features': feats}

    # Trend reversal detection (short vs medium sign flip)
    if np.isfinite(ret_20) and abs(ret_20) > 0.004 and abs(ret_5) > 0.002 and (np.sign(ret_5) != np.sign(ret_20)):
        return {'regime': 'TREND_REVERSAL', 'confidence': 0.58, 'version': 'regime-v2', 'reason': '5-bar momentum flipped against 20-bar trend', 'features': feats}

    # Graded trend states
    if np.isfinite(pct_pos):
        if pct_pos >= 0.70 and ret_5 > 0.0025:
            return {'regime': 'STRONG_BULLISH', 'confidence': 0.78, 'version': 'regime-v2', 'reason': 'Strong positive breadth & momentum', 'features': feats}
        if pct_pos >= 0.58 and ret_5 > 0.0008:
            return {'regime': 'WEAK_BULLISH', 'confidence': 0.62, 'version': 'regime-v2', 'reason': 'Mildly positive breadth & upward drift', 'features': feats}
        if pct_pos <= 0.30 and ret_5 < -0.0025:
            return {'regime': 'STRONG_BEARISH', 'confidence': 0.78, 'version': 'regime-v2', 'reason': 'Strong negative breadth & downward momentum', 'features': feats}
        if pct_pos <= 0.42 and ret_5 < -0.0008:
            return {'regime': 'WEAK_BEARISH', 'confidence': 0.62, 'version': 'regime-v2', 'reason': 'Mildly negative breadth & downward drift', 'features': feats}
        if 0.44 <= pct_pos <= 0.56 and abs(ret_5) <= 0.0012:
            return {'regime': 'SIDEWAYS', 'confidence': 0.64, 'version': 'regime-v2', 'reason': 'Balanced breadth, range-bound', 'features': feats}

    return {'regime': 'UNCERTAIN', 'confidence': 0.40, 'version': 'regime-v2', 'reason': 'Mixed market signals; refusing to force regime', 'features': feats}
