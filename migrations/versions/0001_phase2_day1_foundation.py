"""Phase 2 Day 1 data engineering foundation

Revision ID: 0001_phase2_day1
Revises:
Create Date: 2026-12-26 10:35:00
"""
from alembic import op
import sqlalchemy as sa

revision = '0001_phase2_day1'
down_revision = None
branch_labels = None
depends_on = None


def _table_exists(bind, table_name: str) -> bool:
    return sa.inspect(bind).has_table(table_name)


def _column_exists(bind, table_name: str, column_name: str) -> bool:
    if not _table_exists(bind, table_name):
        return False
    cols = {c['name'] for c in sa.inspect(bind).get_columns(table_name)}
    return column_name in cols


def upgrade() -> None:
    bind = op.get_bind()

    if not _table_exists(bind, 'sector_master'):
        op.create_table(
            'sector_master',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('sector_name', sa.String(length=64), nullable=False),
            sa.Column('sector_symbol', sa.String(length=32), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('sector_name', name='uq_sector_master_name'),
        )
        op.create_index('ix_sector_master_sector_name', 'sector_master', ['sector_name'], unique=True)

    if not _table_exists(bind, 'stock_master'):
        op.create_table(
            'stock_master',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('symbol', sa.String(length=24), nullable=False),
            sa.Column('exchange', sa.String(length=16), nullable=False, server_default='NSE'),
            sa.Column('company_name', sa.String(length=128), nullable=False, server_default=''),
            sa.Column('sector_id', sa.Integer(), sa.ForeignKey('sector_master.id'), nullable=True),
            sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('symbol', name='uq_stock_master_symbol'),
        )
        op.create_index('ix_stock_master_symbol', 'stock_master', ['symbol'], unique=True)
        op.create_index('ix_stock_master_sector_id', 'stock_master', ['sector_id'])
        op.create_index('ix_stock_master_is_active', 'stock_master', ['is_active'])

    if not _table_exists(bind, 'historical_candles'):
        op.create_table(
            'historical_candles',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('symbol', sa.String(length=24), nullable=False),
            sa.Column('timeframe', sa.String(length=12), nullable=False),
            sa.Column('timestamp_utc', sa.DateTime(timezone=True), nullable=False),
            sa.Column('open', sa.Numeric(precision=14, scale=4), nullable=False),
            sa.Column('high', sa.Numeric(precision=14, scale=4), nullable=False),
            sa.Column('low', sa.Numeric(precision=14, scale=4), nullable=False),
            sa.Column('close', sa.Numeric(precision=14, scale=4), nullable=False),
            sa.Column('volume', sa.BigInteger(), nullable=False, server_default='0'),
            sa.Column('provider', sa.String(length=32), nullable=False, server_default='yahoo_finance'),
            sa.Column('validation_status', sa.String(length=24), nullable=False, server_default='PENDING'),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('symbol', 'timeframe', 'timestamp_utc', name='uq_historical_candles_sym_tf_ts'),
        )
        op.create_index('ix_historical_candles_symbol', 'historical_candles', ['symbol'])
        op.create_index('ix_historical_candles_timeframe', 'historical_candles', ['timeframe'])
        op.create_index('ix_historical_candles_timestamp_utc', 'historical_candles', ['timestamp_utc'])
        op.create_index('ix_historical_candles_validation_status', 'historical_candles', ['validation_status'])
        op.create_index('ix_historical_candles_sym_tf_ts', 'historical_candles', ['symbol', 'timeframe', 'timestamp_utc'])

    if not _table_exists(bind, 'market_indices'):
        op.create_table(
            'market_indices',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('symbol', sa.String(length=32), nullable=False),
            sa.Column('timeframe', sa.String(length=12), nullable=False),
            sa.Column('timestamp_utc', sa.DateTime(timezone=True), nullable=False),
            sa.Column('open', sa.Numeric(precision=14, scale=4), nullable=False),
            sa.Column('high', sa.Numeric(precision=14, scale=4), nullable=False),
            sa.Column('low', sa.Numeric(precision=14, scale=4), nullable=False),
            sa.Column('close', sa.Numeric(precision=14, scale=4), nullable=False),
            sa.Column('volume', sa.BigInteger(), nullable=False, server_default='0'),
            sa.Column('provider', sa.String(length=32), nullable=False, server_default='yahoo_finance'),
            sa.UniqueConstraint('symbol', 'timeframe', 'timestamp_utc', name='uq_market_indices_sym_tf_ts'),
        )
        op.create_index('ix_market_indices_symbol', 'market_indices', ['symbol'])
        op.create_index('ix_market_indices_timeframe', 'market_indices', ['timeframe'])
        op.create_index('ix_market_indices_timestamp_utc', 'market_indices', ['timestamp_utc'])
        op.create_index('ix_market_indices_sym_tf_ts', 'market_indices', ['symbol', 'timeframe', 'timestamp_utc'])

    if not _table_exists(bind, 'system_health'):
        op.create_table(
            'system_health',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('component', sa.String(length=64), nullable=False),
            sa.Column('status', sa.String(length=24), nullable=False, server_default='UNKNOWN'),
            sa.Column('last_success_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('last_failure_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('error_message', sa.Text(), nullable=True),
            sa.Column('metadata', sa.JSON(), nullable=True),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('component', name='uq_system_health_component'),
        )
        op.create_index('ix_system_health_component', 'system_health', ['component'], unique=True)
        op.create_index('ix_system_health_status', 'system_health', ['status'])

    # Extend existing ai_prediction_logs table instead of creating a duplicate
    if not _table_exists(bind, 'ai_prediction_logs'):
        op.create_table(
            'ai_prediction_logs',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('symbol', sa.String(length=20), nullable=False),
            sa.Column('horizon_minutes', sa.Integer(), server_default='30'),
            sa.Column('entry_price', sa.Float(), nullable=False),
            sa.Column('predicted_price', sa.Float(), nullable=False),
            sa.Column('predicted_return_pct', sa.Float(), nullable=False),
            sa.Column('prob_up', sa.Float(), server_default='50.0'),
            sa.Column('signal', sa.String(length=12), server_default='HOLD'),
            sa.Column('model_identifier', sa.String(length=64), nullable=True, server_default='ridge_intraday_v1'),
            sa.Column('top_drivers', sa.String(length=255), server_default='[]'),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('verify_after', sa.DateTime(timezone=True), nullable=False),
            sa.Column('verified', sa.Boolean(), server_default=sa.text('false')),
            sa.Column('actual_price', sa.Float(), nullable=True),
            sa.Column('actual_return_pct', sa.Float(), nullable=True),
            sa.Column('direction_correct', sa.Boolean(), nullable=True),
            sa.Column('error_pct', sa.Float(), nullable=True),
        )
        op.create_index('ix_ai_prediction_logs_symbol', 'ai_prediction_logs', ['symbol'])
        op.create_index('ix_ai_prediction_logs_created_at', 'ai_prediction_logs', ['created_at'])
        op.create_index('ix_ai_prediction_logs_verify_after', 'ai_prediction_logs', ['verify_after'])
        op.create_index('ix_ai_prediction_logs_verified', 'ai_prediction_logs', ['verified'])
        op.create_index('ix_ai_prediction_logs_model_identifier', 'ai_prediction_logs', ['model_identifier'])
    elif not _column_exists(bind, 'ai_prediction_logs', 'model_identifier'):
        with op.batch_alter_table('ai_prediction_logs') as batch_op:
            batch_op.add_column(
                sa.Column('model_identifier', sa.String(length=64), nullable=True, server_default='ridge_intraday_v1')
            )
            batch_op.create_index('ix_ai_prediction_logs_model_identifier', ['model_identifier'])


def downgrade() -> None:
    bind = op.get_bind()

    if _column_exists(bind, 'ai_prediction_logs', 'model_identifier'):
        existing_idxs = {idx['name'] for idx in sa.inspect(bind).get_indexes('ai_prediction_logs')}
        with op.batch_alter_table('ai_prediction_logs') as batch_op:
            if 'ix_ai_prediction_logs_model_identifier' in existing_idxs:
                batch_op.drop_index('ix_ai_prediction_logs_model_identifier')
            batch_op.drop_column('model_identifier')

    for table_name in ('system_health', 'market_indices', 'historical_candles', 'stock_master', 'sector_master'):
        if _table_exists(bind, table_name):
            op.drop_table(table_name)
