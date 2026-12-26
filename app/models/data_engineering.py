"""
Phase 2 Data Engineering ORM models.
Shares `app.db.Model` with existing models in `app/models/trading.py` (no duplicate metadata).
"""
from datetime import datetime, timezone
from app import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SectorMaster(db.Model):
    __tablename__ = 'sector_master'

    id = db.Column(db.Integer, primary_key=True)
    sector_name = db.Column(db.String(64), unique=True, nullable=False, index=True)
    sector_symbol = db.Column(db.String(32), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class StockMaster(db.Model):
    __tablename__ = 'stock_master'

    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(24), unique=True, nullable=False, index=True)
    exchange = db.Column(db.String(16), nullable=False, default='NSE')
    company_name = db.Column(db.String(128), nullable=False, default='')
    sector_id = db.Column(db.Integer, db.ForeignKey('sector_master.id'), nullable=True, index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    sector = db.relationship('SectorMaster', backref=db.backref('stocks', lazy='dynamic'))


class HistoricalCandle(db.Model):
    __tablename__ = 'historical_candles'
    __table_args__ = (
        db.UniqueConstraint('symbol', 'timeframe', 'timestamp_utc', name='uq_historical_candles_sym_tf_ts'),
        db.Index('ix_historical_candles_sym_tf_ts', 'symbol', 'timeframe', 'timestamp_utc'),
    )

    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(24), nullable=False, index=True)
    timeframe = db.Column(db.String(12), nullable=False, index=True)
    timestamp_utc = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    open = db.Column(db.Numeric(14, 4), nullable=False)
    high = db.Column(db.Numeric(14, 4), nullable=False)
    low = db.Column(db.Numeric(14, 4), nullable=False)
    close = db.Column(db.Numeric(14, 4), nullable=False)
    volume = db.Column(db.BigInteger, nullable=False, default=0)
    provider = db.Column(db.String(32), nullable=False, default='yahoo_finance')
    validation_status = db.Column(db.String(24), nullable=False, default='PENDING', index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class MarketIndex(db.Model):
    __tablename__ = 'market_indices'
    __table_args__ = (
        db.UniqueConstraint('symbol', 'timeframe', 'timestamp_utc', name='uq_market_indices_sym_tf_ts'),
        db.Index('ix_market_indices_sym_tf_ts', 'symbol', 'timeframe', 'timestamp_utc'),
    )

    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(32), nullable=False, index=True)
    timeframe = db.Column(db.String(12), nullable=False, index=True)
    timestamp_utc = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    open = db.Column(db.Numeric(14, 4), nullable=False)
    high = db.Column(db.Numeric(14, 4), nullable=False)
    low = db.Column(db.Numeric(14, 4), nullable=False)
    close = db.Column(db.Numeric(14, 4), nullable=False)
    volume = db.Column(db.BigInteger, nullable=False, default=0)
    provider = db.Column(db.String(32), nullable=False, default='yahoo_finance')


class SystemHealth(db.Model):
    __tablename__ = 'system_health'

    id = db.Column(db.Integer, primary_key=True)
    component = db.Column(db.String(64), unique=True, nullable=False, index=True)
    status = db.Column(db.String(24), nullable=False, default='UNKNOWN', index=True)
    last_success_at = db.Column(db.DateTime(timezone=True), nullable=True)
    last_failure_at = db.Column(db.DateTime(timezone=True), nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    # Column name in DB is literally `metadata`; attribute renamed to avoid SQLAlchemy Base.metadata clash
    metadata_json = db.Column('metadata', db.JSON, nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)
