"""Reproducible Parquet research dataset exporter with JSON manifest metadata."""
import json
import os
import tempfile
from datetime import datetime, timezone
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


class DatasetParquetExporter:
    def __init__(self, root_dir: str | None = None):
        self.root_dir = root_dir or os.environ.get('DATASET_DIR') or os.path.join('data', 'datasets')

    def export_snapshot(
        self,
        features: pd.DataFrame,
        labels: pd.DataFrame | None,
        dataset_version: str,
        feature_version: str,
        label_version: str,
        validation_summary: dict[str, Any],
    ) -> dict[str, Any]:
        snap_dir = os.path.join(self.root_dir, dataset_version)
        os.makedirs(snap_dir, exist_ok=True)

        feat_path = os.path.join(snap_dir, 'features.parquet')
        self._atomic_write(features, feat_path)

        labels_path = None
        if labels is not None and not labels.empty:
            labels_path = os.path.join(snap_dir, 'labels.parquet')
            self._atomic_write(labels, labels_path)

        symbols = sorted(features['symbol'].dropna().unique().tolist()) if 'symbol' in features.columns else []
        ts_min = str(features['timestamp_utc'].min()) if 'timestamp_utc' in features.columns and len(features) else None
        ts_max = str(features['timestamp_utc'].max()) if 'timestamp_utc' in features.columns and len(features) else None

        manifest = {
            'dataset_version': dataset_version,
            'feature_version': feature_version,
            'label_version': label_version,
            'generated_at_utc': datetime.now(timezone.utc).isoformat(),
            'symbols_count': len(symbols),
            'symbols': symbols,
            'rows_features': int(len(features)),
            'rows_labels': int(len(labels)) if labels is not None else 0,
            'columns_features': int(len(features.columns)),
            'date_range': {'start_utc': ts_min, 'end_utc': ts_max},
            'validation_report': validation_summary,
            'files': {'features': feat_path, 'labels': labels_path},
        }
        manifest_path = os.path.join(snap_dir, 'manifest.json')
        with open(manifest_path, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, indent=2)
        manifest['manifest_path'] = manifest_path
        return manifest

    @staticmethod
    def _atomic_write(df: pd.DataFrame, dst: str) -> None:
        table = pa.Table.from_pandas(df, preserve_index=False)
        fd, tmp = tempfile.mkstemp(prefix='.ds_', suffix='.tmp.parquet', dir=os.path.dirname(dst))
        os.close(fd)
        try:
            pq.write_table(table, tmp, compression='zstd')
            with open(tmp, 'rb') as vf:
                n_rows = pq.read_table(vf).num_rows
            if n_rows != len(df):
                raise IOError(f'Dataset verify failed for {dst}: {n_rows} != {len(df)}')
            os.replace(tmp, dst)
        except Exception:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
