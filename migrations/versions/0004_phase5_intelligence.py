"""Phase 5 prediction intelligence, ensemble, regime, quality, ranking, and drift tables."""
from alembic import op
import sqlalchemy as sa

revision = '0004_phase5_intelligence'
down_revision = '0003_phase4_models'
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())

    if 'ensemble_registry' not in existing:
        op.create_table(
            'ensemble_registry',
            sa.Column('ensemble_id', sa.String(length=64), primary_key=True),
            sa.Column('horizon', sa.String(length=12), nullable=False),
            sa.Column('method', sa.String(length=48), nullable=False),
            sa.Column('dataset_version', sa.String(length=64), nullable=False),
            sa.Column('members_json', sa.JSON(), nullable=False),
            sa.Column('status', sa.String(length=24), nullable=False, server_default='VALIDATION'),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index('ix_ensemble_registry_horizon', 'ensemble_registry', ['horizon'])
        op.create_index('ix_ensemble_registry_status', 'ensemble_registry', ['status'])

    if 'ensemble_weights' not in existing:
        op.create_table(
            'ensemble_weights',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('ensemble_id', sa.String(length=64), sa.ForeignKey('ensemble_registry.ensemble_id'), nullable=False),
            sa.Column('regime', sa.String(length=32), nullable=False, server_default='GLOBAL'),
            sa.Column('model_name', sa.String(length=64), nullable=False),
            sa.Column('weight', sa.Float(), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('ensemble_id', 'regime', 'model_name', name='uq_ens_weight_key'),
        )
        op.create_index('ix_ensemble_weights_ensemble_id', 'ensemble_weights', ['ensemble_id'])

    if 'market_regime_history' not in existing:
        op.create_table(
            'market_regime_history',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('timestamp_utc', sa.DateTime(timezone=True), nullable=False),
            sa.Column('regime', sa.String(length=32), nullable=False),
            sa.Column('confidence', sa.Float(), nullable=False, server_default='0'),
            sa.Column('reason', sa.Text(), nullable=True),
            sa.Column('features_json', sa.JSON(), nullable=True),
            sa.Column('version', sa.String(length=32), nullable=False, server_default='regime-rules-v1'),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('timestamp_utc', 'version', name='uq_regime_ts_ver'),
        )
        op.create_index('ix_market_regime_history_timestamp_utc', 'market_regime_history', ['timestamp_utc'])
        op.create_index('ix_market_regime_history_regime', 'market_regime_history', ['regime'])

    if 'prediction_quality_history' not in existing:
        op.create_table(
            'prediction_quality_history',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('symbol', sa.String(length=24), nullable=False),
            sa.Column('horizon', sa.String(length=12), nullable=False),
            sa.Column('timestamp_utc', sa.DateTime(timezone=True), nullable=False),
            sa.Column('quality_score', sa.Float(), nullable=False),
            sa.Column('quality_band', sa.String(length=24), nullable=False),
            sa.Column('agreement_score', sa.Float(), nullable=False, server_default='0'),
            sa.Column('disagreement_level', sa.String(length=16), nullable=False, server_default='MODERATE'),
            sa.Column('components_json', sa.JSON(), nullable=True),
            sa.Column('reasons_json', sa.JSON(), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('symbol', 'horizon', 'timestamp_utc', name='uq_quality_sym_h_ts'),
        )
        op.create_index('ix_prediction_quality_history_symbol', 'prediction_quality_history', ['symbol'])
        op.create_index('ix_prediction_quality_history_horizon', 'prediction_quality_history', ['horizon'])
        op.create_index('ix_prediction_quality_history_timestamp_utc', 'prediction_quality_history', ['timestamp_utc'])

    if 'opportunity_rankings' not in existing:
        op.create_table(
            'opportunity_rankings',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('rank', sa.Integer(), nullable=False),
            sa.Column('symbol', sa.String(length=24), nullable=False),
            sa.Column('sector', sa.String(length=64), nullable=False, server_default='Other'),
            sa.Column('horizon', sa.String(length=12), nullable=False),
            sa.Column('timestamp_utc', sa.DateTime(timezone=True), nullable=False),
            sa.Column('reference_price', sa.Numeric(14, 4), nullable=False),
            sa.Column('regime', sa.String(length=32), nullable=False),
            sa.Column('predicted_direction', sa.String(length=12), nullable=False),
            sa.Column('prob_down', sa.Float(), nullable=False),
            sa.Column('prob_neutral', sa.Float(), nullable=False),
            sa.Column('prob_up', sa.Float(), nullable=False),
            sa.Column('q10_return', sa.Float(), nullable=False),
            sa.Column('q50_return', sa.Float(), nullable=False),
            sa.Column('q90_return', sa.Float(), nullable=False),
            sa.Column('estimated_cost_pct', sa.Float(), nullable=False),
            sa.Column('net_return_est_pct', sa.Float(), nullable=False),
            sa.Column('quality_score', sa.Float(), nullable=False),
            sa.Column('agreement_score', sa.Float(), nullable=False),
            sa.Column('disagreement_level', sa.String(length=16), nullable=False),
            sa.Column('ranking_score', sa.Float(), nullable=False),
            sa.Column('decision_status', sa.String(length=24), nullable=False),
            sa.Column('reason_codes_json', sa.JSON(), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('symbol', 'horizon', 'timestamp_utc', name='uq_opp_sym_h_ts'),
        )
        op.create_index('ix_opp_h_ts_rank', 'opportunity_rankings', ['horizon', 'timestamp_utc', 'rank'])
        op.create_index('ix_opportunity_rankings_symbol', 'opportunity_rankings', ['symbol'])
        op.create_index('ix_opportunity_rankings_decision_status', 'opportunity_rankings', ['decision_status'])

    if 'model_health_history' not in existing:
        op.create_table(
            'model_health_history',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('horizon', sa.String(length=12), nullable=False),
            sa.Column('status', sa.String(length=24), nullable=False),
            sa.Column('max_psi', sa.Float(), nullable=False, server_default='0'),
            sa.Column('sample_count', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('details_json', sa.JSON(), nullable=True),
            sa.Column('checked_at', sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index('ix_model_health_history_horizon', 'model_health_history', ['horizon'])
        op.create_index('ix_model_health_history_checked_at', 'model_health_history', ['checked_at'])

    if 'model_health_events' not in existing:
        op.create_table(
            'model_health_events',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('horizon', sa.String(length=12), nullable=False),
            sa.Column('severity', sa.String(length=16), nullable=False),
            sa.Column('event_type', sa.String(length=48), nullable=False),
            sa.Column('message', sa.Text(), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index('ix_model_health_events_horizon', 'model_health_events', ['horizon'])
        op.create_index('ix_model_health_events_created_at', 'model_health_events', ['created_at'])

    if 'ensemble_evaluation_results' not in existing:
        op.create_table(
            'ensemble_evaluation_results',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('horizon', sa.String(length=12), nullable=False),
            sa.Column('dataset_version', sa.String(length=64), nullable=False),
            sa.Column('strategy_name', sa.String(length=48), nullable=False),
            sa.Column('metrics_json', sa.JSON(), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index('ix_ensemble_evaluation_results_horizon', 'ensemble_evaluation_results', ['horizon'])


def downgrade() -> None:
    for tbl in (
        'ensemble_evaluation_results',
        'model_health_events',
        'model_health_history',
        'opportunity_rankings',
        'prediction_quality_history',
        'market_regime_history',
        'ensemble_weights',
        'ensemble_registry',
    ):
        op.drop_table(tbl)
