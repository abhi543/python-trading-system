"""Phase 2 Day 7 tests for FastAPI data-health service and security controls."""
import shutil

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient

from app import create_app
from app.fastapi_app import app as fastapi_app
from app.security import hash_secret, verify_secret


@pytest.fixture
def client():
    return TestClient(fastapi_app)


def test_password_and_key_hashing():
    hashed = hash_secret('s3cr3t-pass!', iterations=1000)
    assert hashed.startswith('pbkdf2_sha256$')
    assert 's3cr3t-pass!' not in hashed
    assert verify_secret('s3cr3t-pass!', hashed) is True
    assert verify_secret('wrong', hashed) is False


def test_fastapi_health_and_data_health(client, tmp_path, monkeypatch):
    dst = tmp_path / 'fastapi_test.db'
    shutil.copy2('trading.db', dst)
    db_url = f"sqlite:///{dst.as_posix()}"
    cfg = AlembicConfig('alembic.ini')
    cfg.set_main_option('sqlalchemy.url', db_url)
    cfg.cmd_opts = type('CmdOpts', (), {'x': [f'db_url={db_url}']})()
    command.upgrade(cfg, 'head')

    import app.database as db_mod
    db_mod._standalone_engine = None
    monkeypatch.setenv('DATABASE_URL', db_url)

    r_h = client.get('/health')
    assert r_h.status_code == 200
    assert r_h.json()['status'] == 'healthy'

    r_dh = client.get('/api/data-health')
    assert r_dh.status_code == 200
    data = r_dh.json()
    assert data['database']['connected'] is True
    assert 'active_symbols' in data
    assert 'worker_status' in data
    assert 'DATABASE_URL' not in r_dh.text

    # Reset cached standalone engine so later tests use default config
    db_mod._standalone_engine = None


def test_protected_endpoints_reject_unauthorized_and_accept_valid_key(client, monkeypatch):
    worker_key = 'test-worker-key-xyz'
    admin_pw = 'test-admin-pw-abc'
    monkeypatch.setenv('WORKER_API_KEY_HASH', hash_secret(worker_key, iterations=1000))
    monkeypatch.setenv('ADMIN_PASSWORD_HASH', hash_secret(admin_pw, iterations=1000))

    # Missing auth -> 401
    assert client.get('/api/worker-status').status_code == 401
    assert client.post('/api/admin/ingest-now', json={}).status_code == 401

    # Invalid key -> 401
    assert client.get('/api/worker-status', headers={'X-API-Key': 'wrong'}).status_code == 401

    # Valid worker key -> 200
    r_ok = client.get('/api/worker-status', headers={'X-API-Key': worker_key})
    assert r_ok.status_code == 200
    assert r_ok.json()['caller'] == 'worker'
    assert worker_key not in r_ok.text

    # Valid admin password -> 200
    r_admin = client.get('/api/worker-status', headers={'X-Admin-Password': admin_pw})
    assert r_admin.status_code == 200
    assert r_admin.json()['caller'] == 'admin'
    assert admin_pw not in r_admin.text


def test_flask_existing_routes_still_healthy():
    flask_app = create_app()
    tc = flask_app.test_client()
    for path in ('/', '/bot', '/health'):
        assert tc.get(path).status_code == 200
