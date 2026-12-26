"""
Atomic partitioned Parquet archive exporter & verifier.
Layout: {root}/{symbol}/{timeframe}/{year}/{month:02d}/candles.parquet

Configurable via ARCHIVE_DIR (local/mounted persistent volume). Remote S3/R2
object-storage config keys are documented for production deployments.
"""
import os
import tempfile
from collections import defaultdict
from datetime import datetime
from typing import Any, Iterable

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


class ParquetArchiveStore:
    def __init__(self, root_dir: str | None = None):
        self.root_dir = root_dir or os.environ.get('ARCHIVE_DIR') or os.path.join('data', 'archives')

    def partition_path(self, symbol: str, timeframe: str, year: int, month: int) -> str:
        safe_sym = symbol.replace('^', 'IDX_').replace('&', '_AND_')
        return os.path.join(self.root_dir, safe_sym, timeframe, f'{year:04d}', f'{month:02d}', 'candles.parquet')

    def export_rows(self, rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        Atomically export validated candle dicts into partitioned Parquet files.
        Merges with existing partition data (deduplicating on symbol/timeframe/timestamp_utc),
        writes to a temp file, verifies readability, then replaces atomically.
        """
        grouped: dict[tuple[str, str, int, int], list[dict[str, Any]]] = defaultdict(list)
        for r in rows:
            ts = r['timestamp_utc']
            if isinstance(ts, str):
                ts = datetime.fromisoformat(ts)
            key = (r['symbol'], r['timeframe'], ts.year, ts.month)
            grouped[key].append({
                'symbol': str(r['symbol']),
                'timeframe': str(r['timeframe']),
                'timestamp_utc': ts,
                'open': float(r['open']),
                'high': float(r['high']),
                'low': float(r['low']),
                'close': float(r['close']),
                'volume': int(r['volume']),
                'provider': str(r.get('provider', 'yahoo_finance')),
                'validation_status': str(r.get('validation_status', 'VALID')),
            })

        exported: list[dict[str, Any]] = []
        for (sym, tf, year, month), items in grouped.items():
            dst = self.partition_path(sym, tf, year, month)
            os.makedirs(os.path.dirname(dst), exist_ok=True)

            df_new = pd.DataFrame(items)
            if os.path.exists(dst):
                df_old = pq.read_table(dst).to_pandas()
                df = pd.concat([df_old, df_new], ignore_index=True)
            else:
                df = df_new

            df['timestamp_utc'] = pd.to_datetime(df['timestamp_utc'], utc=True)
            df = df.drop_duplicates(subset=['symbol', 'timeframe', 'timestamp_utc'], keep='last')
            df = df.sort_values('timestamp_utc').reset_index(drop=True)

            table = pa.Table.from_pandas(df, preserve_index=False)

            fd, tmp_path = tempfile.mkstemp(prefix='.candles_', suffix='.tmp.parquet', dir=os.path.dirname(dst))
            os.close(fd)
            try:
                pq.write_table(table, tmp_path, compression='zstd')
                # Verify readability and row count before atomic replace (explicitly close handle for Windows)
                with open(tmp_path, 'rb') as vf:
                    check_rows = pq.read_table(vf).num_rows
                if check_rows != len(df):
                    raise IOError(f'Parquet verify failed for {dst}: expected {len(df)} rows, got {check_rows}')
                os.replace(tmp_path, dst)
                exported.append({
                    'path': dst,
                    'symbol': sym,
                    'timeframe': tf,
                    'year': year,
                    'month': month,
                    'rows': len(df),
                    'verified': True,
                })
            except Exception:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
                raise

        return exported

    def read_partition(self, symbol: str, timeframe: str, year: int, month: int) -> pd.DataFrame:
        dst = self.partition_path(symbol, timeframe, year, month)
        if not os.path.exists(dst):
            raise FileNotFoundError(f'Archive partition not found: {dst}')
        return pq.read_table(dst).to_pandas()
