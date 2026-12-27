import os
from sqlalchemy.pool import NullPool

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

SERVERLESS_ENV_KEYS = (
    'VERCEL',
    'VERCEL_ENV',
    'VERCEL_REGION',
    'AWS_LAMBDA_FUNCTION_NAME',
    'LAMBDA_TASK_ROOT',
)


def is_serverless_env() -> bool:
    return any(k in os.environ for k in SERVERLESS_ENV_KEYS)


def _preferred_pg_driver() -> str:
    """Use psycopg v3 when installed; fall back cleanly to psycopg2 on serverless builders."""
    try:
        import psycopg  # noqa: F401
        return 'postgresql+psycopg://'
    except ImportError:
        try:
            import psycopg2  # noqa: F401
            return 'postgresql+psycopg2://'
        except ImportError:
            return 'postgresql+psycopg://'


def normalize_database_url(raw_url: str) -> str:
    """Normalize legacy postgres:// or postgresql:// URLs to use an available Postgres driver."""
    url = (raw_url or '').strip()
    if url.startswith('postgres://'):
        return _preferred_pg_driver() + url[len('postgres://'):]
    if url.startswith('postgresql://') and not url.startswith('postgresql+'):
        return _preferred_pg_driver() + url[len('postgresql://'):]
    return url


def get_database_uri() -> str:
    raw = os.environ.get('DATABASE_URL') or os.environ.get('POSTGRES_URL')
    if raw:
        return normalize_database_url(raw)

    if is_serverless_env():
        return 'sqlite:////tmp/trading.db'

    try:
        test_path = os.path.join(BASE_DIR, '.perm_test')
        with open(test_path, 'w') as f:
            f.write('1')
        os.remove(test_path)
        return f"sqlite:///{os.path.join(BASE_DIR, 'trading.db')}"
    except Exception:
        return 'sqlite:////tmp/trading.db'


def get_engine_options(database_uri: str | None = None) -> dict:
    """
    Environment-aware SQLAlchemy engine options:
    - Serverless (Vercel) + Postgres: NullPool to avoid exhausting DB connections.
    - Persistent (Railway/local) + Postgres: QueuePool with pre-ping and recycle.
    - SQLite: check_same_thread=False for safe multi-threaded access.
    """
    uri = database_uri or get_database_uri()
    if uri.startswith('sqlite:'):
        return {'connect_args': {'check_same_thread': False}}

    if is_serverless_env():
        return {
            'poolclass': NullPool,
            'pool_pre_ping': True,
        }

    return {
        'pool_size': int(os.environ.get('DB_POOL_SIZE', 5)),
        'max_overflow': int(os.environ.get('DB_MAX_OVERFLOW', 5)),
        'pool_timeout': int(os.environ.get('DB_POOL_TIMEOUT', 15)),
        'pool_recycle': int(os.environ.get('DB_POOL_RECYCLE', 1800)),
        'pool_pre_ping': True,
    }


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'trading-system-secret-key-change-me')
    SQLALCHEMY_DATABASE_URI = get_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = get_engine_options(SQLALCHEMY_DATABASE_URI)
    INITIAL_CASH = float(os.environ.get('INITIAL_CASH', 50000.0))
    ALPHA_INITIAL_CASH = float(os.environ.get('ALPHA_INITIAL_CASH', 20000.0))
