"""
Phase 5 Prediction Intelligence & Adaptive AI Engine persistent tables.
Shares `app.db.Model` with Phases 1-4 (additive only, zero duplicate metadata).
"""
from datetime import datetime, timezone
from app import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EnsembleRegistryRow(db.Model):
    __tablename__ = 'ensemble_registry'

    ensemble_id = db.Column(db.String(64), primary_key=True)
    horizon = db.Column(db.String(12), nullable=False, index=True)
    method = db.Column(db.String(48), nullable=False)
    dataset_version = db.Column(db.String(64), nullable=False)
    members_json = db.Column(db.JSON, nullable=False)
    status = db.Column(db.String(24), nullable=False, default='VALIDATION', index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class EnsembleWeightRow(db.Model):
    __tablename__ = 'ensemble_weights'
    __table_args__ = (
        db.UniqueConstraint('ensemble_id', 'regime', 'model_name', name='uq_ens_weight_key'),
    )

    id = db.Column(db.Integer, primary_key=True)
    ensemble_id = db.Column(db.String(64), db.ForeignKey('ensemble_registry.ensemble_id'), nullable=False, index=True)
    regime = db.Column(db.String(32), nullable=False, default='GLOBAL')
    model_name = db.Column(db.String(64), nullable=False)
    weight = db.Column(db.Float, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class MarketRegimeHistoryRow(db.Model):
    __tablename__ = 'market_regime_history'
    __table_args__ = (
        db.UniqueConstraint('timestamp_utc', 'version', name='uq_regime_ts_ver'),
    )

    id = db.Column(db.Integer, primary_key=True)
    timestamp_utc = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    regime = db.Column(db.String(32), nullable=False, index=True)
    confidence = db.Column(db.Float, nullable=False, default=0.0)
    reason = db.Column(db.Text, nullable=True)
    features_json = db.Column(db.JSON, nullable=True)
    version = db.Column(db.String(32), nullable=False, default='regime-rules-v1')
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class PredictionQualityHistoryRow(db.Model):
    __tablename__ = 'prediction_quality_history'
    __table_args__ = (
        db.UniqueConstraint('symbol', 'horizon', 'timestamp_utc', name='uq_quality_sym_h_ts'),
    )

    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(24), nullable=False, index=True)
    horizon = db.Column(db.String(12), nullable=False, index=True)
    timestamp_utc = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    quality_score = db.Column(db.Float, nullable=False)
    quality_band = db.Column(db.String(24), nullable=False)
    agreement_score = db.Column(db.Float, nullable=False, default=0.0)
    disagreement_level = db.Column(db.String(16), nullable=False, default='MODERATE')
    components_json = db.Column(db.JSON, nullable=True)
    reasons_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class OpportunityRankingRow(db.Model):
    __tablename__ = 'opportunity_rankings'
    __table_args__ = (
        db.UniqueConstraint('symbol', 'horizon', 'timestamp_utc', name='uq_opp_sym_h_ts'),
        db.Index('ix_opp_h_ts_rank', 'horizon', 'timestamp_utc', 'rank'),
    )

    id = db.Column(db.Integer, primary_key=True)
    rank = db.Column(db.Integer, nullable=False)
    symbol = db.Column(db.String(24), nullable=False, index=True)
    sector = db.Column(db.String(64), nullable=False, default='Other')
    horizon = db.Column(db.String(12), nullable=False, index=True)
    timestamp_utc = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    reference_price = db.Column(db.Numeric(14, 4), nullable=False)
    regime = db.Column(db.String(32), nullable=False)
    predicted_direction = db.Column(db.String(12), nullable=False)
    prob_down = db.Column(db.Float, nullable=False)
    prob_neutral = db.Column(db.Float, nullable=False)
    prob_up = db.Column(db.Float, nullable=False)
    q10_return = db.Column(db.Float, nullable=False)
    q50_return = db.Column(db.Float, nullable=False)
    q90_return = db.Column(db.Float, nullable=False)
    estimated_cost_pct = db.Column(db.Float, nullable=False)
    net_return_est_pct = db.Column(db.Float, nullable=False)
    quality_score = db.Column(db.Float, nullable=False)
    agreement_score = db.Column(db.Float, nullable=False)
    disagreement_level = db.Column(db.String(16), nullable=False)
    ranking_score = db.Column(db.Float, nullable=False)
    decision_status = db.Column(db.String(24), nullable=False, index=True)
    reason_codes_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class ModelHealthHistoryRow(db.Model):
    __tablename__ = 'model_health_history'

    id = db.Column(db.Integer, primary_key=True)
    horizon = db.Column(db.String(12), nullable=False, index=True)
    status = db.Column(db.String(24), nullable=False)
    max_psi = db.Column(db.Float, nullable=False, default=0.0)
    sample_count = db.Column(db.Integer, nullable=False, default=0)
    details_json = db.Column(db.JSON, nullable=True)
    checked_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow, index=True)


class ModelHealthEventRow(db.Model):
    __tablename__ = 'model_health_events'

    id = db.Column(db.Integer, primary_key=True)
    horizon = db.Column(db.String(12), nullable=False, index=True)
    severity = db.Column(db.String(16), nullable=False)
    event_type = db.Column(db.String(48), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow, index=True)


class EnsembleEvaluationResultRow(db.Model):
    __tablename__ = 'ensemble_evaluation_results'

    id = db.Column(db.Integer, primary_key=True)
    horizon = db.Column(db.String(12), nullable=False, index=True)
    dataset_version = db.Column(db.String(64), nullable=False)
    strategy_name = db.Column(db.String(48), nullable=False)
    metrics_json = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)
