"""
Phase 6 Forecast Accountability, Continuous Learning & Model Governance tables.
Shares `app.db.Model` with Phases 1-5 (additive only, zero destructive changes).
Reuses existing `prediction_outcomes`, `model_predictions`, and `model_health_history`.
"""
from datetime import datetime, timezone
from app import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PredictionEvaluationHistoryRow(db.Model):
    __tablename__ = 'prediction_evaluation_history'

    id = db.Column(db.Integer, primary_key=True)
    prediction_id = db.Column(db.Integer, db.ForeignKey('model_predictions.id'), nullable=False, index=True)
    outcome_status = db.Column(db.String(24), nullable=False, index=True)  # PENDING, COMPLETED, INVALID_DATA, MISSING_OUTCOME
    mfe = db.Column(db.Float, nullable=True)
    mae = db.Column(db.Float, nullable=True)
    forecast_error = db.Column(db.Float, nullable=True)
    evaluated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class ModelPerformanceSnapshotRow(db.Model):
    __tablename__ = 'model_performance_snapshots'

    id = db.Column(db.Integer, primary_key=True)
    model_id = db.Column(db.String(64), nullable=False, index=True)
    horizon = db.Column(db.String(12), nullable=False, index=True)
    scope = db.Column(db.String(32), nullable=False, default='GLOBAL')  # GLOBAL / REGIME / SECTOR / STOCK
    scope_value = db.Column(db.String(64), nullable=False, default='ALL')
    sample_count = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(24), nullable=False, default='INSUFFICIENT_DATA')
    metrics_json = db.Column(db.JSON, nullable=False)
    captured_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow, index=True)


class ModelDriftEventRow(db.Model):
    __tablename__ = 'model_drift_events'

    id = db.Column(db.Integer, primary_key=True)
    horizon = db.Column(db.String(12), nullable=False, index=True)
    drift_type = db.Column(db.String(24), nullable=False)  # FEATURE_DRIFT / PREDICTION_DRIFT / CONCEPT_DRIFT
    metric_name = db.Column(db.String(64), nullable=False)
    metric_value = db.Column(db.Float, nullable=False)
    severity = db.Column(db.String(16), nullable=False)
    recommended_action = db.Column(db.Text, nullable=True)
    detected_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow, index=True)


class RetrainingRequestRow(db.Model):
    __tablename__ = 'retraining_requests'

    id = db.Column(db.Integer, primary_key=True)
    horizon = db.Column(db.String(12), nullable=False, index=True)
    trigger_reason = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(24), nullable=False, default='PENDING', index=True)
    requested_by = db.Column(db.String(64), nullable=False, default='system')
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class TrainingRunHistoryRow(db.Model):
    __tablename__ = 'training_run_history'

    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.Integer, db.ForeignKey('retraining_requests.id'), nullable=True)
    horizon = db.Column(db.String(12), nullable=False, index=True)
    dataset_version = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(24), nullable=False, default='RUNNING')
    metrics_json = db.Column(db.JSON, nullable=True)
    duration_s = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class ModelPromotionHistoryRow(db.Model):
    __tablename__ = 'model_promotion_history'

    id = db.Column(db.Integer, primary_key=True)
    model_id = db.Column(db.String(64), nullable=False, index=True)
    previous_model_id = db.Column(db.String(64), nullable=True)
    decision = db.Column(db.String(24), nullable=False)  # APPROVED / REJECTED / ROLLBACK
    decided_by = db.Column(db.String(64), nullable=False)
    reason = db.Column(db.Text, nullable=True)
    decided_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class HistoricalReplayRunRow(db.Model):
    __tablename__ = 'historical_replay_runs'

    id = db.Column(db.Integer, primary_key=True)
    model_version = db.Column(db.String(32), nullable=False)
    start_ts_utc = db.Column(db.DateTime(timezone=True), nullable=False)
    end_ts_utc = db.Column(db.DateTime(timezone=True), nullable=False)
    status = db.Column(db.String(24), nullable=False, default='COMPLETED')
    summary_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class PaperTradeRecordRow(db.Model):
    __tablename__ = 'paper_trade_records'

    id = db.Column(db.Integer, primary_key=True)
    prediction_id = db.Column(db.Integer, db.ForeignKey('model_predictions.id'), nullable=True, index=True)
    symbol = db.Column(db.String(24), nullable=False, index=True)
    side = db.Column(db.String(12), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    entry_price = db.Column(db.Numeric(14, 4), nullable=False)
    exit_price = db.Column(db.Numeric(14, 4), nullable=False)
    gross_pnl = db.Column(db.Float, nullable=False)
    transaction_costs = db.Column(db.Float, nullable=False)
    net_pnl = db.Column(db.Float, nullable=False)
    model_version = db.Column(db.String(32), nullable=False, default='phase4-v1')
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class PaperPortfolioSnapshotRow(db.Model):
    __tablename__ = 'paper_portfolio_snapshots'

    id = db.Column(db.Integer, primary_key=True)
    starting_capital = db.Column(db.Float, nullable=False)
    ending_equity = db.Column(db.Float, nullable=False)
    net_pnl = db.Column(db.Float, nullable=False)
    total_trades = db.Column(db.Integer, nullable=False, default=0)
    win_rate = db.Column(db.Float, nullable=False, default=0.0)
    max_drawdown_pct = db.Column(db.Float, nullable=False, default=0.0)
    captured_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)


class AccountabilityAuditLogRow(db.Model):
    __tablename__ = 'accountability_audit_log'

    id = db.Column(db.Integer, primary_key=True)
    event_type = db.Column(db.String(48), nullable=False, index=True)
    actor = db.Column(db.String(64), nullable=False, default='system')
    details_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow, index=True)
