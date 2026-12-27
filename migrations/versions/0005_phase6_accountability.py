"""Phase 6 forecast accountability, drift, continuous learning, replay, and paper ledger tables."""
from alembic import op
import sqlalchemy as sa

revision = '0005_phase6_accountability'
down_revision = '0004_phase5_intelligence'
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())

    if 'prediction_evaluation_history' not in existing:
        op.create_table(
            'prediction_evaluation_history',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('prediction_id', sa.Integer(), sa.ForeignKey('model_predictions.id'), nullable=False),
            sa.Column('outcome_status', sa.String(length=24), nullable=False),
            sa.Column('mfe', sa.Float(), nullable=True),
            sa.Column('mae', sa.Float(), nullable=True),
            sa.Column('forecast_error', sa.Float(), nullable=True),
            sa.Column('evaluated_at', sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index('ix_pred_eval_hist_pred_id', 'prediction_evaluation_history', ['prediction_id'])

    if 'model_performance_snapshots' not in existing:
        op.create_table(
            'model_performance_snapshots',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('model_id', sa.String(length=64), nullable=False),
            sa.Column('horizon', sa.String(length=12), nullable=False),
            sa.Column('scope', sa.String(length=32), nullable=False, server_default='GLOBAL'),
            sa.Column('scope_value', sa.String(length=64), nullable=False, server_default='ALL'),
            sa.Column('sample_count', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('status', sa.String(length=24), nullable=False, server_default='INSUFFICIENT_DATA'),
            sa.Column('metrics_json', sa.JSON(), nullable=False),
            sa.Column('captured_at', sa.DateTime(timezone=True), nullable=False),
        )

    if 'model_drift_events' not in existing:
        op.create_table(
            'model_drift_events',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('horizon', sa.String(length=12), nullable=False),
            sa.Column('drift_type', sa.String(length=24), nullable=False),
            sa.Column('metric_name', sa.String(length=64), nullable=False),
            sa.Column('metric_value', sa.Float(), nullable=False),
            sa.Column('severity', sa.String(length=16), nullable=False),
            sa.Column('recommended_action', sa.Text(), nullable=True),
            sa.Column('detected_at', sa.DateTime(timezone=True), nullable=False),
        )

    if 'retraining_requests' not in existing:
        op.create_table(
            'retraining_requests',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('horizon', sa.String(length=12), nullable=False),
            sa.Column('trigger_reason', sa.String(length=64), nullable=False),
            sa.Column('status', sa.String(length=24), nullable=False, server_default='PENDING'),
            sa.Column('requested_by', sa.String(length=64), nullable=False, server_default='system'),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )

    if 'training_run_history' not in existing:
        op.create_table(
            'training_run_history',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('request_id', sa.Integer(), sa.ForeignKey('retraining_requests.id'), nullable=True),
            sa.Column('horizon', sa.String(length=12), nullable=False),
            sa.Column('dataset_version', sa.String(length=64), nullable=False),
            sa.Column('status', sa.String(length=24), nullable=False, server_default='RUNNING'),
            sa.Column('metrics_json', sa.JSON(), nullable=True),
            sa.Column('duration_s', sa.Float(), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )

    if 'model_promotion_history' not in existing:
        op.create_table(
            'model_promotion_history',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('model_id', sa.String(length=64), nullable=False),
            sa.Column('previous_model_id', sa.String(length=64), nullable=True),
            sa.Column('decision', sa.String(length=24), nullable=False),
            sa.Column('decided_by', sa.String(length=64), nullable=False),
            sa.Column('reason', sa.Text(), nullable=True),
            sa.Column('decided_at', sa.DateTime(timezone=True), nullable=False),
        )

    if 'historical_replay_runs' not in existing:
        op.create_table(
            'historical_replay_runs',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('model_version', sa.String(length=32), nullable=False),
            sa.Column('start_ts_utc', sa.DateTime(timezone=True), nullable=False),
            sa.Column('end_ts_utc', sa.DateTime(timezone=True), nullable=False),
            sa.Column('status', sa.String(length=24), nullable=False, server_default='COMPLETED'),
            sa.Column('summary_json', sa.JSON(), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )

    if 'paper_trade_records' not in existing:
        op.create_table(
            'paper_trade_records',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('prediction_id', sa.Integer(), sa.ForeignKey('model_predictions.id'), nullable=True),
            sa.Column('symbol', sa.String(length=24), nullable=False),
            sa.Column('side', sa.String(length=12), nullable=False),
            sa.Column('quantity', sa.Integer(), nullable=False),
            sa.Column('entry_price', sa.Numeric(14, 4), nullable=False),
            sa.Column('exit_price', sa.Numeric(14, 4), nullable=False),
            sa.Column('gross_pnl', sa.Float(), nullable=False),
            sa.Column('transaction_costs', sa.Float(), nullable=False),
            sa.Column('net_pnl', sa.Float(), nullable=False),
            sa.Column('model_version', sa.String(length=32), nullable=False, server_default='phase4-v1'),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )

    if 'paper_portfolio_snapshots' not in existing:
        op.create_table(
            'paper_portfolio_snapshots',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('starting_capital', sa.Float(), nullable=False),
            sa.Column('ending_equity', sa.Float(), nullable=False),
            sa.Column('net_pnl', sa.Float(), nullable=False),
            sa.Column('total_trades', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('win_rate', sa.Float(), nullable=False, server_default='0'),
            sa.Column('max_drawdown_pct', sa.Float(), nullable=False, server_default='0'),
            sa.Column('captured_at', sa.DateTime(timezone=True), nullable=False),
        )

    if 'accountability_audit_log' not in existing:
        op.create_table(
            'accountability_audit_log',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('event_type', sa.String(length=48), nullable=False),
            sa.Column('actor', sa.String(length=64), nullable=False, server_default='system'),
            sa.Column('details_json', sa.JSON(), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )


def downgrade() -> None:
    for tbl in (
        'accountability_audit_log',
        'paper_portfolio_snapshots',
        'paper_trade_records',
        'historical_replay_runs',
        'model_promotion_history',
        'training_run_history',
        'retraining_requests',
        'model_drift_events',
        'model_performance_snapshots',
        'prediction_evaluation_history',
    ):
        op.drop_table(tbl)
