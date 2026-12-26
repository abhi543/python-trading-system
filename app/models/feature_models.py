"""
Phase 3 Feature & Label ORM Models (wide structured JSONB/JSON storage for efficiency).
Shares `app.db.Model` with Phases 1-2 — zero duplicate metadata.
"""
from datetime import datetime, timezone
from app import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class FeatureRegistryRow(db.Model):
    __tablename__ = 'feature_registry'

    feature_name = db.Column(db.String(64), primary_key=True)
    category = db.Column(db.String(32), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False, default='')
    formula = db.Column(db.Text, nullable=False, default='')
    source_fields = db.Column(db.String(255), nullable=False, default='')
    timeframe = db.Column(db.String(12), nullable=False, default='5m')
    lookback = db.Column(db.Integer, nullable=False, default=1)
    version = db.Column(db.String(24), nullable=False, default='v1.0.0', index=True)
    status = db.Column(db.String(24), nullable=False, default='ACTIVE', index=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class TechnicalFeatureRow(db.Model):
    __tablename__ = 'technical_features'
    __table_args__ = (
        db.UniqueConstraint('symbol', 'timeframe', 'timestamp_utc', 'feature_version', name='uq_tech_feat_key'),
        db.Index('ix_tech_feat_sym_tf_ts', 'symbol', 'timeframe', 'timestamp_utc'),
    )

    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(24), nullable=False, index=True)
    timeframe = db.Column(db.String(12), nullable=False, index=True)
    timestamp_utc = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    feature_version = db.Column(db.String(24), nullable=False, default='v1.0.0')
    values_json = db.Column(db.JSON, nullable=False)
    calculation_status = db.Column(db.String(24), nullable=False, default='VALID')
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class VolumeFeatureRow(db.Model):
    __tablename__ = 'volume_features'
    __table_args__ = (
        db.UniqueConstraint('symbol', 'timeframe', 'timestamp_utc', 'feature_version', name='uq_vol_feat_key'),
        db.Index('ix_vol_feat_sym_tf_ts', 'symbol', 'timeframe', 'timestamp_utc'),
    )

    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(24), nullable=False, index=True)
    timeframe = db.Column(db.String(12), nullable=False, index=True)
    timestamp_utc = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    feature_version = db.Column(db.String(24), nullable=False, default='v1.0.0')
    values_json = db.Column(db.JSON, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class StatisticalFeatureRow(db.Model):
    __tablename__ = 'statistical_features'
    __table_args__ = (
        db.UniqueConstraint('symbol', 'timeframe', 'timestamp_utc', 'feature_version', name='uq_stat_feat_key'),
        db.Index('ix_stat_feat_sym_tf_ts', 'symbol', 'timeframe', 'timestamp_utc'),
    )

    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(24), nullable=False, index=True)
    timeframe = db.Column(db.String(12), nullable=False, index=True)
    timestamp_utc = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    feature_version = db.Column(db.String(24), nullable=False, default='v1.0.0')
    values_json = db.Column(db.JSON, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class MarketFeatureRow(db.Model):
    __tablename__ = 'market_features'
    __table_args__ = (
        db.UniqueConstraint('timestamp_utc', 'timeframe', 'feature_version', name='uq_mkt_feat_key'),
        db.Index('ix_mkt_feat_ts', 'timestamp_utc'),
    )

    id = db.Column(db.Integer, primary_key=True)
    timestamp_utc = db.Column(db.DateTime(timezone=True), nullable=False)
    timeframe = db.Column(db.String(12), nullable=False, default='5m')
    feature_version = db.Column(db.String(24), nullable=False, default='v1.0.0')
    values_json = db.Column(db.JSON, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class TrainingLabelRow(db.Model):
    __tablename__ = 'training_labels'
    __table_args__ = (
        db.UniqueConstraint('symbol', 'timeframe', 'feature_timestamp', 'horizon', 'label_version', name='uq_train_label_key'),
        db.Index('ix_train_label_sym_ts', 'symbol', 'feature_timestamp'),
    )

    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(24), nullable=False, index=True)
    timeframe = db.Column(db.String(12), nullable=False, default='5m')
    feature_timestamp = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    horizon = db.Column(db.String(12), nullable=False, index=True)
    future_return = db.Column(db.Float, nullable=True)
    future_norm_return = db.Column(db.Float, nullable=True)
    direction_class = db.Column(db.String(12), nullable=True)
    quantile_targets_json = db.Column(db.JSON, nullable=True)
    label_status = db.Column(db.String(24), nullable=False, default='VALID')
    label_version = db.Column(db.String(24), nullable=False, default='v1.0.0')
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)
