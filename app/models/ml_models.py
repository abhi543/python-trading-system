"""
Phase 4 persistent ML Model Registry, Training Runs, Artifacts, Predictions,
Evaluation Results, and Outcomes tables.
Shares `app.db.Model` with Phases 1-3 (zero duplicate metadata).
"""
from datetime import datetime, timezone
from app import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ModelRegistryRow(db.Model):
    __tablename__ = 'model_registry'

    model_id = db.Column(db.String(64), primary_key=True)
    model_name = db.Column(db.String(128), nullable=False)
    algorithm = db.Column(db.String(48), nullable=False, index=True)
    horizon = db.Column(db.String(12), nullable=False, index=True)
    dataset_version = db.Column(db.String(64), nullable=False)
    feature_version = db.Column(db.String(32), nullable=False)
    train_start_utc = db.Column(db.DateTime(timezone=True), nullable=True)
    train_end_utc = db.Column(db.DateTime(timezone=True), nullable=True)
    params_json = db.Column(db.JSON, nullable=True)
    val_metrics_json = db.Column(db.JSON, nullable=True)
    test_metrics_json = db.Column(db.JSON, nullable=True)
    calibration_json = db.Column(db.JSON, nullable=True)
    artifact_uri = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(24), nullable=False, default='EXPERIMENTAL', index=True)
    approval_status = db.Column(db.String(24), nullable=False, default='PENDING')
    software_version = db.Column(db.String(32), nullable=False, default='phase4-v1')
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class ModelTrainingRunRow(db.Model):
    __tablename__ = 'model_training_runs'

    run_id = db.Column(db.String(64), primary_key=True)
    dataset_version = db.Column(db.String(64), nullable=False)
    feature_version = db.Column(db.String(32), nullable=False)
    horizon = db.Column(db.String(12), nullable=False, index=True)
    status = db.Column(db.String(24), nullable=False, default='RUNNING')
    summary_json = db.Column(db.JSON, nullable=True)
    duration_ms = db.Column(db.Float, nullable=True)
    started_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)
    finished_at = db.Column(db.DateTime(timezone=True), nullable=True)


class ModelArtifactRow(db.Model):
    __tablename__ = 'model_artifacts'

    id = db.Column(db.Integer, primary_key=True)
    model_id = db.Column(db.String(64), db.ForeignKey('model_registry.model_id'), nullable=False, index=True)
    artifact_path = db.Column(db.Text, nullable=False)
    sha256_checksum = db.Column(db.String(64), nullable=False)
    size_bytes = db.Column(db.BigInteger, nullable=False, default=0)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class ModelPredictionRow(db.Model):
    __tablename__ = 'model_predictions'
    __table_args__ = (
        db.UniqueConstraint('symbol', 'timestamp_utc', 'horizon', 'model_id', name='uq_model_pred_key'),
        db.Index('ix_model_pred_sym_h_ts', 'symbol', 'horizon', 'timestamp_utc'),
    )

    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(24), nullable=False, index=True)
    sector = db.Column(db.String(64), nullable=False, default='Other')
    timestamp_utc = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    reference_price = db.Column(db.Numeric(14, 4), nullable=False)
    horizon = db.Column(db.String(12), nullable=False, index=True)
    prob_down = db.Column(db.Float, nullable=False)
    prob_neutral = db.Column(db.Float, nullable=False)
    prob_up = db.Column(db.Float, nullable=False)
    predicted_direction = db.Column(db.String(12), nullable=False)
    q10_return = db.Column(db.Float, nullable=False)
    q50_return = db.Column(db.Float, nullable=False)
    q90_return = db.Column(db.Float, nullable=False)
    q10_price = db.Column(db.Numeric(14, 4), nullable=False)
    q50_price = db.Column(db.Numeric(14, 4), nullable=False)
    q90_price = db.Column(db.Numeric(14, 4), nullable=False)
    model_id = db.Column(db.String(64), nullable=False, index=True)
    model_version = db.Column(db.String(32), nullable=False)
    feature_version = db.Column(db.String(32), nullable=False)
    data_quality_status = db.Column(db.String(24), nullable=False, default='VALID')
    decision_status = db.Column(db.String(24), nullable=False, index=True)
    no_trade_reason = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class ModelEvaluationResultRow(db.Model):
    __tablename__ = 'model_evaluation_results'

    id = db.Column(db.Integer, primary_key=True)
    model_id = db.Column(db.String(64), db.ForeignKey('model_registry.model_id'), nullable=False, index=True)
    split_name = db.Column(db.String(24), nullable=False)
    horizon = db.Column(db.String(12), nullable=False)
    metrics_json = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class PredictionOutcomeRow(db.Model):
    __tablename__ = 'prediction_outcomes'

    prediction_id = db.Column(db.Integer, db.ForeignKey('model_predictions.id'), primary_key=True)
    actual_price = db.Column(db.Numeric(14, 4), nullable=False)
    actual_return = db.Column(db.Float, nullable=False)
    actual_direction = db.Column(db.String(12), nullable=False)
    direction_correct = db.Column(db.Boolean, nullable=False)
    in_q10_q90_band = db.Column(db.Boolean, nullable=False)
    abs_error = db.Column(db.Float, nullable=False)
    verified_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)
