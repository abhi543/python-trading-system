"""Phase 2 Days 5-6 tests for ParquetArchiveStore, IngestionService, and APScheduler worker."""
import shutil
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig

from app.database import get_db_session
from app.ingestion.service import IngestionService
from app.models.data_engineering import HistoricalCandle, MarketIndex, SystemHealth
from app.providers.base import DataStatus, MarketDataProvider, NormalizedCandle, ProviderResponse
from app.storage.parquet_store import ParquetArchiveStore
from app.worker.scheduler import build_scheduler


class FakeProvider(MarketDataProvider):
    name = 'fake_provider'

    def __init__(self, fail_symbols=None):
        self.fail_symbols = set(fail_symbols or [])

    def get_quote(self, symbol):
        return ProviderResponse(status=DataStatus.DELAYED, provider=self.name, symbol=symbol)

    def get_historical_candles(self, symbol, timeframe, start=None, end=None):
        if symbol in self.fail_symbols:
            return ProviderResponse(
                status=DataStatus.UNAVAILABLE,
                provider=self.name,
                symbol=symbol,
                timeframe=timeframe,
                error_message='Simulated unavailable symbol',
            )
        ts = datetime(2026, 12, 24, 3, 45, tzinfo=timezone.utc)
        c = NormalizedCandle(
            symbol=symbol,
            exchange='NSE',
            timeframe=timeframe,
            timestamp_utc=ts,
            open=Decimal('100.0000'),
            high=Decimal('102.0000'),
            low=Decimal('99.0000'),
            close=Decimal('101.5000'),
            volume=5000,
            provider=self.name,
            is_complete=True,
        )
        return ProviderResponse(status=DataStatus.DELAYED, provider=self.name, symbol=symbol, timeframe=timeframe, candles=[c])

    def get_latest_candle(self, symbol, timeframe):
        return self.get_historical_candles(symbol, timeframe)

    def get_market_status(self):
        return {'is_open': True}

    def health_check(self):
        return {'provider': self.name, 'healthy': True}


@pytest.fixture
def migrated_temp_db(tmp_path):
    dst = tmp_path / 'ingest_test.db'
    shutil.copy2('trading.db', dst)
    db_url = f"sqlite:///{dst.as_posix()}"
    cfg = AlembicConfig('alembic.ini')
    cfg.set_main_option('sqlalchemy.url', db_url)
    cfg.cmd_opts = type('CmdOpts', (), {'x': [f'db_url={db_url}']})()
    command.upgrade(cfg, 'head')
    return db_url


def test_ingestion_cycle_skips_closed_market_and_is_idempotent(migrated_temp_db):
    svc = IngestionService(provider=FakeProvider())
    # Closed market (Christmas 2026-12-25)
    closed_ts = datetime(2026, 12, 25, 4, 0, tzinfo=timezone.utc)
    r_skip = svc.run_ingestion_cycle(symbols=['RELIANCE.NS'], indices=['^NSEI'], force=False, database_uri=migrated_temp_db, now_utc=closed_ts)
    assert r_skip['skipped'] is True

    # Open session (Thursday 2026-12-24 10:00 IST = 04:30 UTC)
    open_ts = datetime(2026, 12, 24, 4, 30, tzinfo=timezone.utc)
    r1 = svc.run_ingestion_cycle(symbols=['RELIANCE.NS'], indices=['^NSEI'], timeframes=('5m',), database_uri=migrated_temp_db, now_utc=open_ts)
    r2 = svc.run_ingestion_cycle(symbols=['RELIANCE.NS'], indices=['^NSEI'], timeframes=('5m',), database_uri=migrated_temp_db, now_utc=open_ts)
    assert r1['status'] == 'OK'
    assert r2['status'] == 'OK'

    with get_db_session(migrated_temp_db) as session:
        assert session.query(HistoricalCandle).count() == 1
        assert session.query(MarketIndex).count() == 1
        health = session.query(SystemHealth).filter_by(component='ingestion_worker').one()
        assert health.status == 'OK'


def test_backfill_reports_unavailable_and_resumes(migrated_temp_db, tmp_path):
    resume_file = str(tmp_path / 'backfill_progress.json')
    svc = IngestionService(provider=FakeProvider(fail_symbols=['BAD.NS']))
    now_ts = datetime(2026, 12, 24, 6, 0, tzinfo=timezone.utc)

    res1 = svc.run_backfill(
        symbols=['RELIANCE.NS', 'BAD.NS'],
        indices=[],
        timeframes=('5m',),
        resume_file=resume_file,
        database_uri=migrated_temp_db,
        now_utc=now_ts,
    )
    assert res1['completed_count'] == 1
    assert res1['unavailable_count'] == 1
    assert res1['unavailable'][0]['symbol'] == 'BAD.NS'

    # Second run skips RELIANCE.NS from resume checkpoint
    res2 = svc.run_backfill(
        symbols=['RELIANCE.NS', 'BAD.NS'],
        indices=[],
        timeframes=('5m',),
        resume_file=resume_file,
        database_uri=migrated_temp_db,
        now_utc=now_ts,
    )
    assert res2['skipped_from_resume'] == 1


def test_parquet_atomic_export_and_verify(tmp_path):
    store = ParquetArchiveStore(root_dir=str(tmp_path / 'archives'))
    ts1 = datetime(2026, 12, 24, 3, 45, tzinfo=timezone.utc)
    ts2 = datetime(2026, 12, 24, 3, 50, tzinfo=timezone.utc)
    rows = [
        {
            'symbol': 'RELIANCE.NS', 'timeframe': '5m', 'timestamp_utc': ts1,
            'open': 100.0, 'high': 101.0, 'low': 99.5, 'close': 100.5,
            'volume': 1000, 'provider': 'yahoo_finance', 'validation_status': 'VALID',
        },
        {
            'symbol': 'RELIANCE.NS', 'timeframe': '5m', 'timestamp_utc': ts2,
            'open': 100.5, 'high': 102.0, 'low': 100.0, 'close': 101.5,
            'volume': 1500, 'provider': 'yahoo_finance', 'validation_status': 'VALID',
        },
    ]
    exported = store.export_rows(rows)
    assert len(exported) == 1
    assert exported[0]['verified'] is True
    assert exported[0]['rows'] == 2

    df = store.read_partition('RELIANCE.NS', '5m', 2026, 12)
    assert len(df) == 2
    assert list(df['close']) == [100.5, 101.5]

    # Exporting again deduplicates cleanly
    store.export_rows([rows[0]])
    df2 = store.read_partition('RELIANCE.NS', '5m', 2026, 12)
    assert len(df2) == 2


def test_scheduler_registers_controlled_jobs():
    scheduler = build_scheduler(service=IngestionService(provider=FakeProvider()))
    job_ids = {j.id for j in scheduler.get_jobs()}
    assert 'nse_5m_ingest' in job_ids
    assert 'nse_eod_reconcile' in job_ids
    for j in scheduler.get_jobs():
        assert j.max_instances == 1
        assert j.coalesce is True
