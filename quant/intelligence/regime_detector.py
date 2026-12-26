"""
Interpretable, zero-lookahead Market Regime Detector (Phase 5).
Classifies current Nifty 50 environment using ONLY features available at timestamp_utc.
"""
from typing import Any
import numpy as np
import pandas as pd


class MarketRegimeDetector:
    version = 'regime-rules-v1'

    def detect_from_snapshot(self, df: pd.DataFrame) -> dict[str, Any]:
        """
        Classify the market regime at a single timestamp snapshot across available Nifty 50 rows.
        Uses only backward-looking Phase 3 features present in `df`.
        """
        if df is None or df.empty:
            return {
                'regime': 'TRANSITION',
                'confidence': 0.0,
                'features': {},
                'version': self.version,
                'reason': 'Empty market snapshot',
            }

        def _med(col: str, default: float = np.nan) -> float:
            if col not in df.columns:
                return default
            s = pd.to_numeric(df[col], errors='coerce').replace([np.inf, -np.inf], np.nan).dropna()
            return float(s.median()) if len(s) else default

        def _mean(col: str, default: float = np.nan) -> float:
            if col not in df.columns:
                return default
            s = pd.to_numeric(df[col], errors='coerce').replace([np.inf, -np.inf], np.nan).dropna()
            return float(s.mean()) if len(s) else default

        # Breadth / trend / volatility features from Phase 3
        adv_ratio = _med('breadth_adv_ratio', np.nan)
        pct_pos = _med('breadth_pct_positive', np.nan)
        idx_ret = _med('nifty_ret_1', _med('ret_1', 0.0))
        ret_5 = _med('nifty_ret_5', _med('ret_5', 0.0))
        vol_20 = _med('vol_std_20', _med('atr_pct_14', np.nan))
        adx_14 = _med('adx_14', np.nan)
        disp = _med('cs_ret_dispersion', np.nan)
        pct_above_ema20 = _med('breadth_pct_above_ema20', np.nan)

        # Infer breadth if missing directly from ret_1
        if not np.isfinite(pct_pos) and 'ret_1' in df.columns:
            r = pd.to_numeric(df['ret_1'], errors='coerce').dropna()
            pct_pos = float((r > 0).mean()) if len(r) else 0.5
        if not np.isfinite(adv_ratio) and np.isfinite(pct_pos):
            adv_ratio = pct_pos / max(1.0 - pct_pos, 0.05)

        feats = {
            'pct_positive': round(pct_pos, 4) if np.isfinite(pct_pos) else None,
            'adv_ratio': round(adv_ratio, 3) if np.isfinite(adv_ratio) else None,
            'ret_5': round(ret_5, 5) if np.isfinite(ret_5) else None,
            'idx_ret_1': round(idx_ret, 5) if np.isfinite(idx_ret) else None,
            'vol_20': round(vol_20, 6) if np.isfinite(vol_20) else None,
            'adx_14': round(adx_14, 2) if np.isfinite(adx_14) else None,
            'cs_ret_dispersion': round(disp, 5) if np.isfinite(disp) else None,
            'pct_above_ema20': round(pct_above_ema20, 4) if np.isfinite(pct_above_ema20) else None,
        }

        # Rule hierarchy (interpretable, conservative — defaults to TRANSITION when conflicting)
        if np.isfinite(vol_20) and vol_20 >= 0.0045:
            return {'regime': 'HIGH_VOLATILITY', 'confidence': 0.72, 'features': feats, 'version': self.version, 'reason': 'Elevated rolling volatility'}
        if np.isfinite(vol_20) and vol_20 <= 0.0008 and (not np.isfinite(adx_14) or adx_14 < 18):
            return {'regime': 'LOW_VOLATILITY', 'confidence': 0.65, 'features': feats, 'version': self.version, 'reason': 'Compressed volatility & weak trend'}

        bull_score = 0
        bear_score = 0
        if np.isfinite(pct_pos):
            if pct_pos >= 0.60:
                bull_score += 1
            elif pct_pos <= 0.40:
                bear_score += 1
        if np.isfinite(ret_5):
            if ret_5 > 0.0015:
                bull_score += 1
            elif ret_5 < -0.0015:
                bear_score += 1
        if np.isfinite(pct_above_ema20):
            if pct_above_ema20 >= 0.60:
                bull_score += 1
            elif pct_above_ema20 <= 0.40:
                bear_score += 1
        if np.isfinite(adx_14) and adx_14 >= 22:
            if ret_5 > 0:
                bull_score += 1
            elif ret_5 < 0:
                bear_score += 1

        if bull_score >= 2 and bear_score == 0:
            conf = min(0.85, 0.50 + 0.10 * bull_score)
            return {'regime': 'BULLISH_TREND', 'confidence': round(conf, 3), 'features': feats, 'version': self.version, 'reason': 'Broad positive breadth & upward momentum'}
        if bear_score >= 2 and bull_score == 0:
            conf = min(0.85, 0.50 + 0.10 * bear_score)
            return {'regime': 'BEARISH_TREND', 'confidence': round(conf, 3), 'features': feats, 'version': self.version, 'reason': 'Broad negative breadth & downward momentum'}
        if bull_score == 0 and bear_score == 0:
            return {'regime': 'SIDEWAYS', 'confidence': 0.60, 'features': feats, 'version': self.version, 'reason': 'Balanced breadth, range-bound movement'}

        return {'regime': 'TRANSITION', 'confidence': 0.45, 'features': feats, 'version': self.version, 'reason': 'Conflicting breadth and momentum signals'}
