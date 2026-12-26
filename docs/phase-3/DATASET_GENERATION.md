# Dataset Generation (`quant/features/storage/parquet_exporter.py`)

`DatasetParquetExporter.export_snapshot()` produces reproducible versioned snapshots under `data/datasets/{dataset_version}/`:
- `features.parquet` (Zstd-compressed, atomically written & row-count verified)
- `labels.parquet` (Zstd-compressed, strictly separated from features)
- `manifest.json` (`dataset_version`, `feature_version`, `label_version`, `generated_at_utc`, `symbols_count`, `symbols`, `rows_features`, `rows_labels`, `date_range`, `validation_report`)
