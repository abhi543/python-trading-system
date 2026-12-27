import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from config import get_database_uri
from app import db

# Load local .env if present (never prints values) so standalone alembic uses Neon when configured
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'), override=False)
except Exception:
    pass
# Import all models so SQLAlchemy metadata is complete
from app.models import trading  # noqa: F401
from app.models import data_engineering  # noqa: F401
from app.models import feature_models  # noqa: F401
from app.models import ml_models  # noqa: F401
from app.models import intelligence_models  # noqa: F401
from app.models import accountability_models  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Allow runtime override via `-x db_url=...` or `DATABASE_URL` env var
x_args = context.get_x_argument(as_dictionary=True)
resolved_url = x_args.get('db_url') or get_database_uri()
config.set_main_option('sqlalchemy.url', resolved_url.replace('%', '%%'))

target_metadata = db.metadata

# Protect legacy tables that exist in local trading.db from accidental autogenerate drops
PROTECTED_LEGACY_TABLES = {
    'after_hours_accounts',
    'after_hours_positions',
    'after_hours_trade_history',
    'swing_accounts',
    'swing_positions',
    'swing_trade_history',
    'crypto_accounts',
    'crypto_positions',
    'crypto_trade_history',
}


def include_object(object, name, type_, reflected, compare_to):
    if type_ == 'table' and name in PROTECTED_LEGACY_TABLES:
        return False
    return True


def run_migrations_offline() -> None:
    url = config.get_main_option('sqlalchemy.url')
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={'paramstyle': 'named'},
        include_object=include_object,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix='sqlalchemy.',
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        is_sqlite = connection.dialect.name == 'sqlite'
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=include_object,
            compare_type=True,
            render_as_batch=is_sqlite,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
