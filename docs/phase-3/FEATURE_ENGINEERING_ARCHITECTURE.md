# Feature Engineering Architecture

Package layout under `quant/features/`:
- `config.py` — `FeatureConfig`, `FEATURE_VERSION = 'v1.0.0'`, `LABEL_VERSION = 'v1.0.0'`.
- `base.py` — `safe_div`, `ensure_sorted_ohlcv`, `session_date_ist`, `rolling_linreg_slope_r2`.
- `registry.py` — `FeatureDefinition`, `FeatureRegistry`, `build_default_registry()`.
- `price/`, `technical/`, `volume/`, `statistical/`, `market/`, `temporal/`, `normalization/`.
- `validation/` — `validate_feature_matrix` + `detect_future_leakage`.
- `labels/` — strictly separated intraday `1h/2h/3h` target generator.
- `storage/parquet_exporter.py` — atomic Zstd-compressed snapshot + `manifest.json`.
- `pipeline.py` — `FeaturePipeline` (`compute_symbol_features`, `run_universe`).

All DB storage uses wide JSONB/JSON tables (`technical_features`, `volume_features`, `statistical_features`, `market_features`, `feature_registry`, `training_labels`) to avoid row explosion across 50 stocks × ~296 columns.
