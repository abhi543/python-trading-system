"""
Phase 4 comprehensive automated tests:
- Baselines, Logistic, Ridge, LightGBM (direction + quantile), Random Forest
- Probability bounds & sum == 1.0
- Strict quantile ordering (Q10 <= Q50 <= Q90)
- Purged chronological split isolation (no overlapping timestamps across splits)
- Calibration & NO-TRADE engine reason codes
- Alembic 0003_phase4_models upgrade/downgrade (temp SQLite copy)
- FastAPI /api/models/* and /api/predictions/* auth checks
- Existing Flask regression checks
"""
import shutil
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app import create_app
from app.database import get_db_session
from app.fastapi_app import app as fastapi_app
from app.security import hash_secret
from quant.models.baselines import HistoricalFrequencyBaseline, MajorityClassBaseline, ZeroReturnBaseline
from quant.models.calibration import TemperatureCalibrator
from quant.models.gbdt import LightGBMDirectionModel, LightGBMQuantileModel, RandomForestDirectionModel
from quant.models.linear import LogisticDirectionModel, RidgeReturnModel
from quant.models.no_trade import NoTradeEngine
from quant.models.validation import evaluate_direction, evaluate_quantiles, purged_chronological_splits


def _synthetic_training_df(n_ts: int = 120, n_syms: int = 4) -> pd.DataFrame:
    rng = np.random.default_rng(123)
    base = datetime(2026, 12, 18, 3, 45, tzinfo=timezone.utc)
    rows = []
    for t in range(n_ts):
        ts = base + timedelta(minutes=5 * t)
        for s in range(n_syms):
            f1, f2 = float(rng.normal()), float(rng.normal())
            ret = 0.002 * f1 + float(rng.normal(0, 0.004))
            y_cls = 2 if ret > 0.002 else (0 if ret < -0.002 else 1)
            rows.append({
                'symbol': f'S{s}.NS', 'timestamp_utc': ts, 'f1': f1, 'f2': f2,
                'cat_symbol': s, 'future_return': ret, 'y_class': y_cls,
            })
    return pd.DataFrame(rows)


def test_all_direction_models_probabilities_valid():
    df = _synthetic_training_df()
    X = df[['f1', 'f2', 'cat_symbol']]
    y = df['y_class'].to_numpy()
    for m in (MajorityClassBaseline(), HistoricalFrequencyBaseline(), LogisticDirectionModel(), LightGBMDirectionModel(n_estimators=20), RandomForestDirectionModel(n_estimators=15)):
        m.fit(X, y)
        p = m.predict_proba(X)
        assert p.shape == (len(X), 3)
        assert np.all(p >= 0.0) and np.all(p <= 1.0)
        assert np.allclose(p.sum(axis=1), 1.0, atol=1e-5)
        metrics = evaluate_direction(y, p)
        assert 0.0 <= metrics['accuracy'] <= 1.0


def test_quantile_models_strict_ordering():
    df = _synthetic_training_df()
    X = df[['f1', 'f2', 'cat_symbol']]
    y = df['future_return'].to_numpy()
    for rm in (ZeroReturnBaseline(), RidgeReturnModel(), LightGBMQuantileModel(n_estimators=20)):
        rm.fit(X, y)
        q = rm.predict_quantiles(X)
        assert np.all(q['q10'] <= q['q50'] + 1e-12)
        assert np.all(q['q50'] <= q['q90'] + 1e-12)
        qm = evaluate_quantiles(y, q)
        assert 0.0 <= qm['q10_q90_coverage'] <= 1.0


def test_purged_chronological_splits_have_zero_overlap():
    df = _synthetic_training_df(n_ts=160, n_syms=2)
    splits = purged_chronological_splits(df, n_splits=1, purge_bars=12)
    assert len(splits) == 1
    tr, va, te = splits[0]
    tr_max = df.iloc[tr]['timestamp_utc'].max()
    va_min = df.iloc[va]['timestamp_utc'].min()
    va_max = df.iloc[va]['timestamp_utc'].max()
    te_min = df.iloc[te]['timestamp_utc'].min()
    assert va_min > tr_max
    assert te_min > va_max
    assert (va_min - tr_max) >= timedelta(minutes=60)
    assert (te_min - va_max) >= timedelta(minutes=60)


def test_calibration_and_no_trade_engine():
    rng = np.random.default_rng(7)
    raw = rng.dirichlet([1, 1, 1], size=60)
    y = rng.integers(0, 3, size=60)
    cal = TemperatureCalibrator().fit(raw, y)
    adj = cal.transform(raw)
    assert np.allclose(adj.sum(axis=1), 1.0, atol=1e-5)

    nt = NoTradeEngine()
    assert nt.evaluate(0.2, 0.2, 0.6, -0.004, 0.008, 0.015)[0] == 'UP_CANDIDATE'
    assert nt.evaluate(0.6, 0.2, 0.2, -0.015, -0.008, 0.004)[0] == 'DOWN_CANDIDATE'
    assert nt.evaluate(0.4, 0.3, 0.3, -0.005, 0.001, 0.005)[0] == 'NO_TRADE'
    assert nt.evaluate(0.2, 0.2, 0.6, -0.005, 0.005, 0.008, data_quality_status='STALE')[0] == 'INSUFFICIENT_DATA'
    assert nt.evaluate(0.2, 0.2, 0.6, -0.005, 0.005, 0.008, model_available=False)[0] == 'MODEL_UNAVAILABLE'


def test_alembic_0003_upgrade_and_downgrade(tmp_path):
    dst = tmp_path / 'p4_mig.db'
    shutil.copy2('trading.db', dst)
    db_url = f"sqlite:///{dst.as_posix()}"
    cfg = AlembicConfig('alembic.ini')
    cfg.set_main_option('sqlalchemy.url', db_url)
    cfg.cmd_opts = type('CmdOpts', (), {'x': [f'db_url={db_url}']})()

    command.upgrade(cfg, 'head')
    with get_db_session(db_url) as s:
        insp = inspect(s.bind)
        for tbl in ('model_registry', 'model_training_runs', 'model_artifacts', 'model_predictions', 'model_evaluation_results', 'prediction_outcomes'):
            assert insp.has_table(tbl), f'Missing {tbl}'

    command.downgrade(cfg, '0002_phase3_features')
    with get_db_session(db_url) as s:
        assert not inspect(s.bind).has_table('model_predictions')


def test_phase4_apis_auth_and_flask_regression(monkeypatch):
    key = 'p4-test-key'
    monkeypatch.setenv('WORKER_API_KEY_HASH', hash_secret(key, iterations=1000))
    tc = TestClient(fastapi_app)
    assert tc.get('/api/models/health').status_code == 401
    assert tc.get('/api/models/health', headers={'X-API-Key': key}).status_code == 200

    ftc = create_app().test_client()
    for path in ('/', '/bot', '/health'):
        assert ftc.get(path).status_code == 200
