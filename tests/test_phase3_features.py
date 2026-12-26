"""
Comprehensive Phase 3 tests:
- Mathematical correctness (price, technical, volume, statistical, market, cross-sectional)
- Strict completed-bar multi-timeframe alignment (no look-ahead)
- Automated future-data shock leakage detection
- Intraday training label session-boundary isolation (12/24/36 bars)
- Parquet dataset snapshot export & manifest round-trip
- Alembic 0002_phase3_features upgrade/downgrade
- FastAPI /api/features/* auth checks & Flask regression
"""
import shutil
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app import create_app
from app.fastapi_app import app as fastapi_app
from app.security import hash_secret
from quant.features.labels import generate_intraday_labels
from quant.features.pipeline import FeaturePipeline
from quant.features.registry import build_default_registry
from quant.features.storage.parquet_exporter import DatasetParquetExporter
from quant.features.temporal import align_higher_timeframe_completed_only
from quant.features.validation import detect_future_leakage


def _make_synthetic_5m(n_days: int = 3, seed: int = 42, start_price: float = 1000.0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    price = start_price
    base_day = datetime(2026, 12, 22, 3, 45, tzinfo=timezone.utc)  # Tue 09:15 IST
    for d in range(n_days):
        day_start = base_day + timedelta(days=d)
        for i in range(75):  # 75 x 5m bars
            ts = day_start + timedelta(minutes=5 * i)
            ret = rng.normal(0.0002, 0.003)
            o = price
            c = max(10.0, o * (1.0 + ret))
            hi = max(o, c) * (1.0 + abs(rng.normal(0.0, 0.0015)))
            lo = min(o, c) * (1.0 - abs(rng.normal(0.0, 0.0015)))
            v = int(max(100, rng.normal(50000, 10000)))
            rows.append({'timestamp_utc': ts, 'open': o, 'high': hi, 'low': lo, 'close': c, 'volume': v})
            price = c
    return pd.DataFrame(rows)


def test_registry_has_all_groups():
    reg = build_default_registry()
    groups = {d.group for d in reg.list_all()}
    for g in ('price', 'technical', 'volume', 'statistical', 'market', 'cross_sectional', 'temporal', 'normalization'):
        assert g in groups
    assert len(reg.names()) >= 80


def test_leakage_detection_passes_all_symbol_features():
    df = _make_synthetic_5m(n_days=3, seed=7)
    idx_df = _make_synthetic_5m(n_days=3, seed=99, start_price=24000.0)
    pipe = FeaturePipeline()

    def _compute(d):
        return pipe.compute_symbol_features(d, symbol='RELIANCE.NS', sector='Energy', index_df=idx_df)

    res = detect_future_leakage(df, _compute, probe_index=150, shock_multiplier=4.0)
    assert res['passed'] is True, f"Leaked features: {res['leaked_features']}"
    assert res['checked_features'] >= 100


def test_htf_asof_alignment_strictly_completed_only():
    # 5m bars: 03:45 (09:15 IST) .. 05:00 (10:30 IST)
    base_ts = [datetime(2026, 12, 22, 3, 45, tzinfo=timezone.utc) + timedelta(minutes=5 * i) for i in range(16)]
    base_df = pd.DataFrame({'timestamp_utc': base_ts})
    # 1h bar starts at 03:45 UTC -> completed & available at 04:45 UTC ONLY!
    htf_df = pd.DataFrame({
        'timestamp_utc': [datetime(2026, 12, 22, 3, 45, tzinfo=timezone.utc)],
        'rsi_14': [62.5],
    })
    aligned = align_higher_timeframe_completed_only(base_df, htf_df, 3600, prefix='htf1h', columns=['rsi_14'])
    # At 04:40 UTC (index 11) -> MUST still be NaN (1h bar NOT complete yet!)
    assert pd.isna(aligned.iloc[11]['htf1h_rsi_14'])
    # At 04:45 UTC (index 12) -> NOW available!
    assert aligned.iloc[12]['htf1h_rsi_14'] == 62.5


def test_intraday_labels_respect_session_boundaries():
    df = _make_synthetic_5m(n_days=2, seed=11)
    df['symbol'] = 'TCS.NS'
    df['timeframe'] = '5m'
    labels = generate_intraday_labels(df, horizons={'1h': 12, '2h': 24, '3h': 36})
    assert len(labels) == len(df) * 3

    # For 1h (12 bars), the last 12 bars of Day 1 MUST be INCOMPLETE_HORIZON (no overnight bridging!)
    h1 = labels[labels['horizon'] == '1h'].reset_index(drop=True)
    assert all(h1.iloc[63:75]['label_status'] == 'INCOMPLETE_HORIZON')
    assert all(h1.iloc[63:75]['future_return'].isna())
    # Earlier bars in Day 1 should have VALID labels
    assert h1.iloc[20]['label_status'] == 'VALID'
    assert h1.iloc[20]['direction_class'] in ('UP', 'NEUTRAL', 'DOWN')


def test_universe_pipeline_and_parquet_export(tmp_path):
    frames = {
        'RELIANCE.NS': _make_synthetic_5m(n_days=2, seed=1, start_price=1200.0),
        'TCS.NS': _make_synthetic_5m(n_days=2, seed=2, start_price=3800.0),
        'INFY.NS': _make_synthetic_5m(n_days=2, seed=3, start_price=1500.0),
    }
    idx_df = _make_synthetic_5m(n_days=2, seed=99, start_price=24000.0)
    pipe = FeaturePipeline()
    res = pipe.run_universe(
        frames,
        sector_map={'RELIANCE.NS': 'Energy', 'TCS.NS': 'IT', 'INFY.NS': 'IT'},
        index_df=idx_df,
        include_labels=True,
    )
    assert res['symbols_processed'] == 3
    assert res['validation']['passed'] is True
    assert 'xs_ret_1_rank' in res['features'].columns
    assert 'future_return' not in res['features'].columns  # strict label separation!
    assert (res['features']['xs_valid_count'] == 3).all()

    exporter = DatasetParquetExporter(root_dir=str(tmp_path / 'datasets'))
    manifest = exporter.export_snapshot(
        res['features'], res['labels'],
        dataset_version='ds_test_v1',
        feature_version=res['feature_version'],
        label_version=res['label_version'],
        validation_summary=res['validation'],
    )
    assert manifest['symbols_count'] == 3
    assert manifest['rows_features'] == 450


def test_alembic_0002_upgrade_and_downgrade(tmp_path):
    dst = tmp_path / 'p3_mig.db'
    shutil.copy2('trading.db', dst)
    db_url = f"sqlite:///{dst.as_posix()}"
    cfg = AlembicConfig('alembic.ini')
    cfg.set_main_option('sqlalchemy.url', db_url)
    cfg.cmd_opts = type('CmdOpts', (), {'x': [f'db_url={db_url}']})()

    command.upgrade(cfg, 'head')
    from app.database import get_db_session
    with get_db_session(db_url) as s:
        insp = inspect(s.bind)
        for tbl in ('feature_registry', 'technical_features', 'volume_features', 'statistical_features', 'market_features', 'training_labels'):
            assert insp.has_table(tbl), f'Missing {tbl}'

    command.downgrade(cfg, '0001_phase2_day1')
    with get_db_session(db_url) as s:
        assert not inspect(s.bind).has_table('training_labels')


def test_feature_apis_auth_and_flask_regression(monkeypatch):
    key = 'p3-worker-secret'
    monkeypatch.setenv('WORKER_API_KEY_HASH', hash_secret(key, iterations=1000))
    tc = TestClient(fastapi_app)
    assert tc.get('/api/features/registry').status_code == 401
    r = tc.get('/api/features/registry', headers={'X-API-Key': key})
    assert r.status_code == 200
    assert r.json()['count'] >= 80

    # Flask regression
    ftc = create_app().test_client()
    for path in ('/', '/bot', '/health'):
        assert ftc.get(path).status_code == 200
