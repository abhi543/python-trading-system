"""Phase 4 model registry, predictions, evaluations, and outcomes tables

Revision ID: 0003_phase4_models
Revises: 0002_phase3_features
Create Date: 2026-12-26 21:48:00
"""
from alembic import op
import sqlalchemy as sa

revision = '0003_phase4_models'
down_revision = '0002_phase3_features'
branch_labels = None
depends_on = None


def _table_exists(bind, name: str) -> bool:
    return sa.inspect(bind).has_table(name)


def upgrade() -> None:
    bind = op.get_bind()

    if not _table_exists(bind, 'model_registry'):
        op.create_table(
            'model_registry',
            sa.Column('model_id', sa.String(64), primary_key=True),
            sa.Column('model_name', sa.String(128), nullable=False),
            sa.Column('algorithm', sa.String(48), nullable=False),
            sa.Column('horizon', sa.String(12), nullable=False),
            sa.Column('dataset_version', sa.String(64), nullable=False),
            sa.Column('feature_version', sa.String(32), nullable=False),
            sa.Column('train_start_utc', sa.DateTime(timezone=True), nullable=True),
            sa.Column('train_end_utc', sa.DateTime(timezone=True), nullable=True),
            sa.Column('params_json', sa.JSON(), nullable=True),
            sa.Column('val_metrics_json', sa.JSON(), nullable=True),
            sa.Column('test_metrics_json', sa.JSON(), nullable=True),
            sa.Column('calibration_json', sa.JSON(), nullable=True),
            sa.Column('artifact_uri', sa.Text(), nullable=True),
            sa.Column('status', sa.String(24), nullable=False, server_default='EXPERIMENTAL'),
            sa.Column('approval_status', sa.String(24), nullable=False, server_default='PENDING'),
            sa.Column('software_version', sa.String(32), nullable=False, server_default='phase4-v1'),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )

    if not _table_exists(bind, 'model_training_runs'):
        op.create_table(
            'model_training_runs',
            sa.Column('run_id', sa.String(64), primary_key=True),
            sa.Column('dataset_version', sa.String(64), nullable=False),
            sa.Column('feature_version', sa.String(32), nullable=False),
            sa.Column('horizon', sa.String(12), nullable=False),
            sa.Column('status', sa.String(24), nullable=False, server_default='RUNNING'),
            sa.Column('summary_json', sa.JSON(), nullable=True),
            sa.Column('duration_ms', sa.Float(), nullable=True),
            sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        )

    if not _table_exists(bind, 'model_artifacts'):
        op.create_table(
            'model_artifacts',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('model_id', sa.String(64), sa.ForeignKey('model_registry.model_id'), nullable=False),
            sa.Column('artifact_path', sa.Text(), nullable=False),
            sa.Column('sha256_checksum', sa.String(64), nullable=False),
            sa.Column('size_bytes', sa.BigInteger(), nullable=False, server_default='0'),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )

    if not _table_exists(bind, 'model_predictions'):
        op.create_table(
            'model_predictions',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('symbol', sa.String(24), nullable=False),
            sa.Column('sector', sa.String(64), nullable=False, server_default='Other'),
            sa.Column('timestamp_utc', sa.DateTime(timezone=True), nullable=False),
            sa.Column('reference_price', sa.Numeric(14, 4), nullable=False),
            sa.Column('horizon', sa.String(12), nullable=False),
            sa.Column('prob_down', sa.Float(), nullable=False),
            sa.Column('prob_neutral', sa.Float(), nullable=False),
            sa.Column('prob_up', sa.Float(), nullable=False),
            sa.Column('predicted_direction', sa.String(12), nullable=False),
            sa.Column('q10_return', sa.Float(), nullable=False),
            sa.Column('q50_return', sa.Float(), nullable=False),
            sa.Column('q90_return', sa.Float(), nullable=False),
            sa.Column('q10_price', sa.Numeric(14, 4), nullable=False),
            sa.Column('q50_price', sa.Numeric(14, 4), nullable=False),
            sa.Column('q90_price', sa.Numeric(14, 4), nullable=False),
            sa.Column('model_id', sa.String(64), nullable=False),
            sa.Column('model_version', sa.String(32), nullable=False),
            sa.Column('feature_version', sa.String(32), nullable=False),
            sa.Column('data_quality_status', sa.String(24), nullable=False, server_default='VALID'),
            sa.Column('decision_status', sa.String(24), nullable=False),
            sa.Column('no_trade_reason', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('symbol', 'timestamp_utc', 'horizon', 'model_id', name='uq_model_pred_key'),
        )
        op.create_index('ix_model_pred_sym_h_ts', 'model_predictions', ['symbol', 'horizon', 'timestamp_utc'])

    if not _table_exists(bind, 'model_evaluation_results'):
        op.create_table(
            'model_evaluation_results',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('model_id', sa.String(64), sa.ForeignKey('model_registry.model_id'), nullable=False),
            sa.Column('split_name', sa.String(24), nullable=False),
            sa.Column('horizon', sa.String(12), nullable=False),
            sa.Column('metrics_json', sa.JSON(), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )

    if not _table_exists(bind, 'prediction_outcomes'):
        op.create_table(
            'prediction_outcomes',
            sa.Column('prediction_id', sa.Integer(), sa.ForeignKey('model_predictions.id'), primary_key=True),
            sa.Column('actual_price', sa.Numeric(14, 4), nullable=False),
            sa.Column('actual_return', sa.Float(), nullable=False),
            sa.Column('actual_direction', sa.String(12), nullable=False),
            sa.Column('direction_correct', sa.Boolean(), nullable=False),
            sa.Column('in_q10_q90_band', sa.Boolean(), nullable=False),
            sa.Column('abs_error', sa.Float(), nullable=False),
            sa.Column('verified_at', sa.DateTime(timezone=True), nullable=False),
        )


def downgrade() -> None:
    bind = op.get_bind()
    for tbl in (
        'prediction_outcomes',
        'model_evaluation_results',
        'model_predictions',
        'model_artifacts',
        'model_training_runs',
        'model_registry',
    ):
        if _table_exists(bind, tbl):
            op.drop_table(tbl)
