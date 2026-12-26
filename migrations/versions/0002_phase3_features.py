"""Phase 3 feature engineering and training label tables

Revision ID: 0002_phase3_features
Revises: 0001_phase2_day1
Create Date: 2026-12-26 19:12:00
"""
from alembic import op
import sqlalchemy as sa

revision = '0002_phase3_features'
down_revision = '0001_phase2_day1'
branch_labels = None
depends_on = None


def _table_exists(bind, name: str) -> bool:
    return sa.inspect(bind).has_table(name)


def upgrade() -> None:
    bind = op.get_bind()

    if not _table_exists(bind, 'feature_registry'):
        op.create_table(
            'feature_registry',
            sa.Column('feature_name', sa.String(64), primary_key=True),
            sa.Column('category', sa.String(32), nullable=False),
            sa.Column('description', sa.Text(), nullable=False, server_default=''),
            sa.Column('formula', sa.Text(), nullable=False, server_default=''),
            sa.Column('source_fields', sa.String(255), nullable=False, server_default=''),
            sa.Column('timeframe', sa.String(12), nullable=False, server_default='5m'),
            sa.Column('lookback', sa.Integer(), nullable=False, server_default='1'),
            sa.Column('version', sa.String(24), nullable=False, server_default='v1.0.0'),
            sa.Column('status', sa.String(24), nullable=False, server_default='ACTIVE'),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        )

    for tbl, uq_name in (
        ('technical_features', 'uq_tech_feat_key'),
        ('volume_features', 'uq_vol_feat_key'),
        ('statistical_features', 'uq_stat_feat_key'),
    ):
        if not _table_exists(bind, tbl):
            cols = [
                sa.Column('id', sa.Integer(), primary_key=True),
                sa.Column('symbol', sa.String(24), nullable=False),
                sa.Column('timeframe', sa.String(12), nullable=False),
                sa.Column('timestamp_utc', sa.DateTime(timezone=True), nullable=False),
                sa.Column('feature_version', sa.String(24), nullable=False, server_default='v1.0.0'),
                sa.Column('values_json', sa.JSON(), nullable=False),
                sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
                sa.UniqueConstraint('symbol', 'timeframe', 'timestamp_utc', 'feature_version', name=uq_name),
            ]
            if tbl == 'technical_features':
                cols.insert(6, sa.Column('calculation_status', sa.String(24), nullable=False, server_default='VALID'))
            op.create_table(tbl, *cols)
            op.create_index(f'ix_{tbl}_sym_tf_ts', tbl, ['symbol', 'timeframe', 'timestamp_utc'])

    if not _table_exists(bind, 'market_features'):
        op.create_table(
            'market_features',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('timestamp_utc', sa.DateTime(timezone=True), nullable=False),
            sa.Column('timeframe', sa.String(12), nullable=False, server_default='5m'),
            sa.Column('feature_version', sa.String(24), nullable=False, server_default='v1.0.0'),
            sa.Column('values_json', sa.JSON(), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('timestamp_utc', 'timeframe', 'feature_version', name='uq_mkt_feat_key'),
        )

    if not _table_exists(bind, 'training_labels'):
        op.create_table(
            'training_labels',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('symbol', sa.String(24), nullable=False),
            sa.Column('timeframe', sa.String(12), nullable=False, server_default='5m'),
            sa.Column('feature_timestamp', sa.DateTime(timezone=True), nullable=False),
            sa.Column('horizon', sa.String(12), nullable=False),
            sa.Column('future_return', sa.Float(), nullable=True),
            sa.Column('future_norm_return', sa.Float(), nullable=True),
            sa.Column('direction_class', sa.String(12), nullable=True),
            sa.Column('quantile_targets_json', sa.JSON(), nullable=True),
            sa.Column('label_status', sa.String(24), nullable=False, server_default='VALID'),
            sa.Column('label_version', sa.String(24), nullable=False, server_default='v1.0.0'),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('symbol', 'timeframe', 'feature_timestamp', 'horizon', 'label_version', name='uq_train_label_key'),
        )
        op.create_index('ix_train_label_sym_ts', 'training_labels', ['symbol', 'feature_timestamp'])


def downgrade() -> None:
    bind = op.get_bind()
    for tbl in ('training_labels', 'market_features', 'statistical_features', 'volume_features', 'technical_features', 'feature_registry'):
        if _table_exists(bind, tbl):
            op.drop_table(tbl)
