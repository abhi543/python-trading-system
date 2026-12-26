"""
Phase 2 Day 1 Database Foundation Tests.
Runs strictly against temporary SQLite copies — never modifies live `trading.db`.
"""
import os
import shutil
import sqlite3
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from config import normalize_database_url, get_engine_options
from app import create_app
from app.database import get_db_session, check_database_connection, upsert_rows
from app.models.data_engineering import (
    SectorMaster,
    StockMaster,
    HistoricalCandle,
    MarketIndex,
    SystemHealth,
)
from scripts.seed_nifty50 import seed_nifty50


def _make_alembic_cfg(db_url: str) -> AlembicConfig:
    cfg = AlembicConfig('alembic.ini')
    cfg.set_main_option('sqlalchemy.url', db_url)
    cfg.cmd_opts = type('CmdOpts', (), {'x': [f'db_url={db_url}']})()
    return cfg


@pytest.fixture
def temp_trading_db_url(tmp_path):
    """Copies live trading.db into a temporary directory so tests never mutate live data."""
    dst = tmp_path / 'trading_copy.db'
    shutil.copy2('trading.db', dst)
    return f"sqlite:///{dst.as_posix()}", dst


def test_normalize_database_url():
    assert normalize_database_url('postgres://u:p@host/db') == 'postgresql+psycopg://u:p@host/db'
    assert normalize_database_url('postgresql://u:p@host/db') == 'postgresql+psycopg://u:p@host/db'
    assert normalize_database_url('postgresql+psycopg://u:p@host/db') == 'postgresql+psycopg://u:p@host/db'
    assert normalize_database_url('sqlite:///local.db') == 'sqlite:///local.db'


def test_engine_options_pooling():
    sqlite_opts = get_engine_options('sqlite:///tmp.db')
    assert 'connect_args' in sqlite_opts
    pg_opts = get_engine_options('postgresql+psycopg://u:p@host/db')
    assert pg_opts['pool_pre_ping'] is True


def test_alembic_upgrade_downgrade_preserves_existing_data(temp_trading_db_url):
    db_url, db_path = temp_trading_db_url

    # Capture existing counts before migration
    conn = sqlite3.connect(db_path)
    before_logs = conn.execute('SELECT COUNT(*) FROM ai_prediction_logs').fetchone()[0]
    before_trades = conn.execute('SELECT COUNT(*) FROM trade_history').fetchone()[0]
    before_legacy = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='after_hours_accounts'").fetchone()[0]
    conn.close()

    cfg = _make_alembic_cfg(db_url)
    command.upgrade(cfg, 'head')

    with get_db_session(db_url) as session:
        health = check_database_connection(session)
        assert health['connected'] is True
        insp = inspect(session.bind)
        for tbl in ('sector_master', 'stock_master', 'historical_candles', 'market_indices', 'system_health'):
            assert insp.has_table(tbl), f'Missing table {tbl}'
        ai_cols = {c['name'] for c in insp.get_columns('ai_prediction_logs')}
        assert 'model_identifier' in ai_cols

    # Verify existing rows and legacy tables are untouched
    conn = sqlite3.connect(db_path)
    after_logs = conn.execute('SELECT COUNT(*) FROM ai_prediction_logs').fetchone()[0]
    after_trades = conn.execute('SELECT COUNT(*) FROM trade_history').fetchone()[0]
    after_legacy = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='after_hours_accounts'").fetchone()[0]
    conn.close()
    assert after_logs == before_logs
    assert after_trades == before_trades
    assert after_legacy == before_legacy

    # Test rollback
    command.downgrade(cfg, 'base')
    with get_db_session(db_url) as session:
        insp = inspect(session.bind)
        assert not insp.has_table('historical_candles')
        ai_cols = {c['name'] for c in insp.get_columns('ai_prediction_logs')}
        assert 'model_identifier' not in ai_cols

    # Re-apply cleanly
    command.upgrade(cfg, 'head')
    with get_db_session(db_url) as session:
        assert inspect(session.bind).has_table('historical_candles')


def test_unique_constraint_and_idempotent_upsert(temp_trading_db_url):
    db_url, _ = temp_trading_db_url
    cfg = _make_alembic_cfg(db_url)
    command.upgrade(cfg, 'head')

    ts = datetime(2026, 12, 24, 3, 45, 0, tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    row_v1 = {
        'symbol': 'RELIANCE.NS',
        'timeframe': '5m',
        'timestamp_utc': ts,
        'open': Decimal('1225.0000'),
        'high': Decimal('1230.0000'),
        'low': Decimal('1224.0000'),
        'close': Decimal('1228.5000'),
        'volume': 100000,
        'provider': 'yahoo_finance',
        'validation_status': 'VALID',
        'created_at': now,
        'updated_at': now,
    }
    row_v2 = dict(row_v1, close=Decimal('1229.7500'), volume=125000)

    # First upsert inserts 1 row; second upsert updates in place (no duplicate)
    with get_db_session(db_url) as session:
        upsert_rows(
            session,
            HistoricalCandle,
            [row_v1],
            ['symbol', 'timeframe', 'timestamp_utc'],
            ['open', 'high', 'low', 'close', 'volume', 'provider', 'validation_status', 'updated_at'],
        )
    with get_db_session(db_url) as session:
        upsert_rows(
            session,
            HistoricalCandle,
            [row_v2],
            ['symbol', 'timeframe', 'timestamp_utc'],
            ['open', 'high', 'low', 'close', 'volume', 'provider', 'validation_status', 'updated_at'],
        )

    with get_db_session(db_url) as session:
        rows = session.query(HistoricalCandle).filter_by(symbol='RELIANCE.NS', timeframe='5m').all()
        assert len(rows) == 1
        assert Decimal(str(rows[0].close)) == Decimal('1229.7500')
        assert rows[0].volume == 125000

    # Raw duplicate INSERT must fail due to unique constraint
    with pytest.raises(IntegrityError):
        with get_db_session(db_url) as session:
            session.add(HistoricalCandle(**row_v1))


def test_seed_nifty50_idempotent(temp_trading_db_url):
    db_url, _ = temp_trading_db_url
    command.upgrade(_make_alembic_cfg(db_url), 'head')

    res1 = seed_nifty50(db_url)
    res2 = seed_nifty50(db_url)
    assert res1['stocks'] == 50
    assert res2['stocks'] == 50

    with get_db_session(db_url) as session:
        assert session.query(StockMaster).count() == 50
        assert session.query(SectorMaster).count() == res1['sectors']


def test_system_health_and_market_index_models(temp_trading_db_url):
    db_url, _ = temp_trading_db_url
    command.upgrade(_make_alembic_cfg(db_url), 'head')

    now = datetime.now(timezone.utc)
    with get_db_session(db_url) as session:
        session.add(SystemHealth(
            component='ingestion_worker',
            status='OK',
            last_success_at=now,
            metadata_json={'scanned': 50},
            updated_at=now,
        ))
        session.add(MarketIndex(
            symbol='^NSEI',
            timeframe='5m',
            timestamp_utc=now,
            open=Decimal('24100.0000'),
            high=Decimal('24120.5000'),
            low=Decimal('24090.0000'),
            close=Decimal('24115.2500'),
            volume=0,
            provider='yahoo_finance',
        ))

    with get_db_session(db_url) as session:
        h = session.query(SystemHealth).filter_by(component='ingestion_worker').one()
        assert h.status == 'OK'
        assert h.metadata_json['scanned'] == 50
        idx = session.query(MarketIndex).filter_by(symbol='^NSEI').one()
        assert Decimal(str(idx.close)) == Decimal('24115.2500')


def test_flask_existing_routes_regression():
    app = create_app()
    client = app.test_client()
    for path in ('/', '/bot', '/health'):
        resp = client.get(path)
        assert resp.status_code == 200, f'{path} returned {resp.status_code}'
