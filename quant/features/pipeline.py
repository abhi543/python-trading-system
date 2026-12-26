"""
End-to-end Phase 3 Feature Engineering Pipeline.
Supports single-symbol, multi-symbol (50 Nifty), batch historical, and incremental updates.
Strictly separates features from training labels to guarantee zero target leakage.
"""
import time
from typing import Any, Optional

import pandas as pd

from quant.features.base import ensure_sorted_ohlcv
from quant.features.config import FeatureConfig
from quant.features.labels import generate_intraday_labels
from quant.features.market import compute_cross_sectional_and_breadth, compute_index_context
from quant.features.normalization import (
    apply_cross_sectional_scaling,
    apply_rolling_zscore_and_mad,
    apply_volatility_normalization,
)
from quant.features.price import compute_price_features
from quant.features.registry import build_default_registry
from quant.features.statistical import compute_statistical_features
from quant.features.technical import compute_technical_features
from quant.features.temporal import align_higher_timeframe_completed_only, compute_temporal_features
from quant.features.validation import validate_feature_matrix
from quant.features.volume import compute_volume_features


class FeaturePipeline:
    def __init__(self, config: Optional[FeatureConfig] = None):
        self.config = config or FeatureConfig()
        self.registry = build_default_registry(self.config.feature_version)

    def compute_symbol_features(
        self,
        df: pd.DataFrame,
        symbol: str,
        sector: str = 'Other',
        index_df: Optional[pd.DataFrame] = None,
        htf_1h_df: Optional[pd.DataFrame] = None,
    ) -> pd.DataFrame:
        """Compute all single-symbol backward-looking features (no labels attached)."""
        base = ensure_sorted_ohlcv(df)
        price_f = compute_price_features(base)
        tech_f = compute_technical_features(base)
        vol_f = compute_volume_features(
            base,
            atr_14=tech_f['atr_14'] if 'atr_14' in tech_f else None,
            n_bins=self.config.volume_profile_bins,
        )
        stat_f = compute_statistical_features(
            base,
            windows=self.config.stat_windows,
            regime_window=self.config.vol_regime_window,
            regime_quantiles=self.config.vol_regime_quantiles,
        )
        idx_f = compute_index_context(base, index_df, prefix='nifty')
        temp_f = compute_temporal_features(base)

        parts = [
            pd.DataFrame({
                'symbol': symbol,
                'sector': sector,
                'timeframe': self.config.primary_timeframe,
                'timestamp_utc': base['timestamp_utc'],
                'open': base['open'],
                'high': base['high'],
                'low': base['low'],
                'close': base['close'],
                'volume': base['volume'],
                'feature_version': self.config.feature_version,
            }, index=base.index),
            price_f,
            tech_f,
            vol_f,
            stat_f,
            idx_f,
            temp_f,
        ]

        # Strictly completed-bar 1h context joined onto 5m rows
        if htf_1h_df is not None and not htf_1h_df.empty:
            htf_base = ensure_sorted_ohlcv(htf_1h_df)
            htf_tech = compute_technical_features(htf_base)
            htf_full = pd.concat([htf_base[['timestamp_utc', 'close']], htf_tech[['rsi_14', 'atr_pct_14']]], axis=1)
            htf_full['ret_1'] = htf_full['close'].pct_change(1)
            htf_aligned = align_higher_timeframe_completed_only(
                base, htf_full, htf_duration_seconds=3600, prefix='htf1h',
                columns=['ret_1', 'rsi_14', 'atr_pct_14'],
            )
            parts.append(htf_aligned)

        combined = pd.concat(parts, axis=1)

        # Leakage-safe volatility & rolling historical normalizations
        norm_vol = apply_volatility_normalization(combined)
        norm_rz = apply_rolling_zscore_and_mad(combined, ['ret_1', 'ret_5', 'rsi_14', 'vwap_dist'], window=60)
        return pd.concat([combined, norm_vol, norm_rz], axis=1)

    def run_universe(
        self,
        symbol_frames: dict[str, pd.DataFrame],
        sector_map: Optional[dict[str, str]] = None,
        index_df: Optional[pd.DataFrame] = None,
        htf_1h_map: Optional[dict[str, pd.DataFrame]] = None,
        include_labels: bool = True,
    ) -> dict[str, Any]:
        """Compute global aligned feature matrix + separate labels + validation report."""
        t0 = time.monotonic()
        sector_map = sector_map or {}
        htf_1h_map = htf_1h_map or {}

        sym_dfs = []
        label_dfs = []
        failed_symbols = []

        for sym, raw_df in symbol_frames.items():
            if raw_df is None or len(raw_df) == 0:
                failed_symbols.append(sym)
                continue
            try:
                f_df = self.compute_symbol_features(
                    raw_df,
                    symbol=sym,
                    sector=sector_map.get(sym, 'Other'),
                    index_df=index_df,
                    htf_1h_df=htf_1h_map.get(sym),
                )
                sym_dfs.append(f_df)
                if include_labels:
                    l_df = generate_intraday_labels(
                        f_df[['symbol', 'timeframe', 'timestamp_utc', 'open', 'high', 'low', 'close']],
                        horizons=self.config.intraday_horizons,
                        neutral_atr_mult=self.config.neutral_atr_multiplier,
                        label_version=self.config.label_version,
                    )
                    label_dfs.append(l_df)
            except Exception as exc:
                failed_symbols.append(f'{sym}: {exc}')

        if not sym_dfs:
            return {
                'features': pd.DataFrame(),
                'labels': pd.DataFrame(),
                'validation': {'passed': False, 'total_rows': 0},
                'failed_symbols': failed_symbols,
                'duration_ms': round((time.monotonic() - t0) * 1000.0, 2),
            }

        panel = pd.concat(sym_dfs, ignore_index=True)
        panel = compute_cross_sectional_and_breadth(panel)
        xs_rz = apply_cross_sectional_scaling(panel, ['ret_1', 'ret_5', 'rsi_14', 'rvol_20'])
        panel = pd.concat([panel, xs_rz], axis=1)

        validation = validate_feature_matrix(panel, max_null_pct=self.config.max_null_pct_warning)
        labels = pd.concat(label_dfs, ignore_index=True) if label_dfs else pd.DataFrame()

        return {
            'features': panel,
            'labels': labels,
            'validation': validation.to_dict(),
            'symbols_processed': len(sym_dfs),
            'failed_symbols': failed_symbols,
            'feature_count': len(panel.columns),
            'feature_version': self.config.feature_version,
            'label_version': self.config.label_version,
            'duration_ms': round((time.monotonic() - t0) * 1000.0, 2),
        }
