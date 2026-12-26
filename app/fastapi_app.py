"""
Phase 2 FastAPI Data & Health Service (Railway Service A).
Coexists with the existing Flask app on Vercel and shares `app.database`
and `app.models.data_engineering` (zero duplicate ORM models).

Start command:
    uvicorn app.fastapi_app:app --host 0.0.0.0 --port ${PORT:-8000}
"""
import logging
import os
from typing import Optional

try:
    from dotenv import load_dotenv
    load_dotenv('.env')
except Exception:
    pass

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.database import check_database_connection, get_db_session
from app.ingestion.service import IngestionService
from app.models.data_engineering import HistoricalCandle, MarketIndex, StockMaster, SystemHealth
from app.providers.config import get_active_provider
from app.security import (
    SlidingWindowRateLimiter,
    is_production_env,
    verify_admin_password,
    verify_worker_api_key,
)

logger = logging.getLogger('fastapi_service')

app = FastAPI(
    title='ALGO-TRADE Pro — Quant Data Service',
    version='2.0.0',
    docs_url=None if is_production_env() else '/docs',
    redoc_url=None,
)

_default_origins = [
    'https://python-trading-system.vercel.app',
    'https://python-trading-system-iota.vercel.app',
    'http://127.0.0.1:5000',
    'http://localhost:5000',
]
_env_origins = os.environ.get('ALLOWED_ORIGINS', '')
_allowed_origins = [o.strip() for o in _env_origins.split(',') if o.strip()] or _default_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=['GET', 'POST'],
    allow_headers=['Authorization', 'Content-Type', 'X-API-Key', 'X-Admin-Password'],
)

_rate_limiter = SlidingWindowRateLimiter(
    max_requests=int(os.environ.get('API_RATE_LIMIT_PER_MIN', 120)),
    window_seconds=60,
)


@app.middleware('http')
async def rate_limit_middleware(request: Request, call_next):
    if request.url.path != '/health':
        client_ip = request.client.host if request.client else 'unknown'
        if not _rate_limiter.allow(client_ip):
            return JSONResponse(status_code=429, content={'error': 'Rate limit exceeded'})
    return await call_next(request)


@app.exception_handler(Exception)
async def sanitized_exception_handler(request: Request, exc: Exception):
    logger.exception('Unhandled FastAPI error on %s', request.url.path)
    return JSONResponse(
        status_code=500,
        content={'error': 'Internal server error'},
    )


def _extract_bearer(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.split(' ', 1)
    if len(parts) == 2 and parts[0].lower() == 'bearer':
        return parts[1].strip()
    return None


def require_worker_or_admin(
    x_api_key: Optional[str] = Header(default=None),
    x_admin_password: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
) -> str:
    bearer = _extract_bearer(authorization)
    if verify_worker_api_key(x_api_key or bearer):
        return 'worker'
    if verify_admin_password(x_admin_password or bearer):
        return 'admin'
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail='Unauthorized: valid worker API key or admin credentials required',
    )


class IngestRequest(BaseModel):
    symbols: Optional[list[str]] = Field(default=None, max_length=60)
    timeframes: list[str] = Field(default=['5m'], max_length=5)
    force: bool = False


class BackfillRequest(BaseModel):
    symbols: Optional[list[str]] = Field(default=None, max_length=60)
    timeframes: list[str] = Field(default=['5m', '15m', '1h', '1d'], max_length=5)


@app.get('/health')
def health():
    return {'status': 'healthy', 'service': 'fastapi-data-service'}


@app.get('/api/data-health')
def data_health():
    db_status = {'connected': False}
    active_symbols = 0
    latest_ts = None
    total_candles = 0
    total_indices = 0
    worker_row = None
    backfill_row = None

    with get_db_session() as session:
        db_status = check_database_connection(session)
        if db_status.get('connected'):
            try:
                active_symbols = session.query(func.count(StockMaster.id)).filter(StockMaster.is_active == True).scalar() or 0  # noqa: E712
                total_candles = session.query(func.count(HistoricalCandle.id)).scalar() or 0
                total_indices = session.query(func.count(MarketIndex.id)).scalar() or 0
                latest_dt = session.query(func.max(HistoricalCandle.timestamp_utc)).scalar()
                latest_ts = latest_dt.isoformat() if latest_dt else None
                worker_row = session.query(SystemHealth).filter_by(component='ingestion_worker').first()
                backfill_row = session.query(SystemHealth).filter_by(component='historical_backfill').first()
            except Exception as exc:
                logger.warning('data_health query warning: %s', exc)

    w_meta = (worker_row.metadata_json or {}) if worker_row else {}
    overall = 'OK' if (db_status.get('connected') and (not worker_row or worker_row.status == 'OK')) else 'DEGRADED'
    if not db_status.get('connected'):
        overall = 'DOWN'

    return {
        'overall_status': overall,
        'database': db_status,
        'active_provider': os.environ.get('MARKET_DATA_PROVIDER', 'yahoo_finance'),
        'active_symbols': active_symbols,
        'total_candles': total_candles,
        'total_index_candles': total_indices,
        'latest_candle_timestamp_utc': latest_ts,
        'last_successful_ingestion': worker_row.last_success_at.isoformat() if (worker_row and worker_row.last_success_at) else None,
        'last_failed_ingestion': worker_row.last_failure_at.isoformat() if (worker_row and worker_row.last_failure_at) else None,
        'missing_candle_count': w_meta.get('missing_intervals', 0),
        'duplicate_count': w_meta.get('duplicate_candles', 0),
        'invalid_candle_count': w_meta.get('validation_failures', 0),
        'worker_status': worker_row.status if worker_row else 'NOT_STARTED',
        'backfill_status': backfill_row.status if backfill_row else 'NOT_STARTED',
        'latest_validation_summary': w_meta,
    }


@app.get('/api/provider-health')
def provider_health():
    provider = get_active_provider()
    return {
        'provider': provider.name,
        'market_status': provider.get_market_status(),
        'health': provider.health_check(),
    }


@app.get('/api/worker-status')
def worker_status(caller: str = Depends(require_worker_or_admin)):
    with get_db_session() as session:
        rows = session.query(SystemHealth).all()
        components = {
            r.component: {
                'status': r.status,
                'last_success_at': r.last_success_at.isoformat() if r.last_success_at else None,
                'last_failure_at': r.last_failure_at.isoformat() if r.last_failure_at else None,
                'error_message': r.error_message,
                'metadata': r.metadata_json,
                'updated_at': r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        }
    return {'caller': caller, 'components': components}


@app.post('/api/admin/ingest-now')
def trigger_ingest_now(payload: IngestRequest, caller: str = Depends(require_worker_or_admin)):
    svc = IngestionService()
    res = svc.run_ingestion_cycle(
        symbols=payload.symbols,
        timeframes=tuple(payload.timeframes),
        force=payload.force,
    )
    return {'triggered_by': caller, 'result': res}


@app.post('/api/admin/backfill')
def trigger_backfill(payload: BackfillRequest, caller: str = Depends(require_worker_or_admin)):
    svc = IngestionService()
    res = svc.run_backfill(
        symbols=payload.symbols,
        timeframes=tuple(payload.timeframes),
    )
    return {'triggered_by': caller, 'result': res}


# ==============================================================================
# PHASE 3: QUANTITATIVE FEATURE RESEARCH APIS (AUTH-PROTECTED)
# ==============================================================================

@app.get('/api/features/health')
def features_health(caller: str = Depends(require_worker_or_admin)):
    from quant.features.config import FEATURE_VERSION, LABEL_VERSION
    with get_db_session() as session:
        db_ok = check_database_connection(session)
    return {
        'status': 'OK' if db_ok.get('connected') else 'DOWN',
        'feature_version': FEATURE_VERSION,
        'label_version': LABEL_VERSION,
        'database': db_ok,
        'caller': caller,
    }


@app.get('/api/features/registry')
def features_registry(group: Optional[str] = None, caller: str = Depends(require_worker_or_admin)):
    from quant.features.registry import build_default_registry
    reg = build_default_registry()
    items = reg.list_all(group=group)
    return {'count': len(items), 'features': [i.to_dict() for i in items]}


@app.get('/api/features/summary')
def features_summary(caller: str = Depends(require_worker_or_admin)):
    from app.models.feature_models import TechnicalFeatureRow, VolumeFeatureRow, StatisticalFeatureRow, MarketFeatureRow, TrainingLabelRow
    with get_db_session() as session:
        return {
            'technical_rows': session.query(func.count(TechnicalFeatureRow.id)).scalar() or 0,
            'volume_rows': session.query(func.count(VolumeFeatureRow.id)).scalar() or 0,
            'statistical_rows': session.query(func.count(StatisticalFeatureRow.id)).scalar() or 0,
            'market_rows': session.query(func.count(MarketFeatureRow.id)).scalar() or 0,
            'training_label_rows': session.query(func.count(TrainingLabelRow.id)).scalar() or 0,
        }


@app.get('/api/features/symbol/{symbol}')
def features_for_symbol(symbol: str, limit: int = 20, caller: str = Depends(require_worker_or_admin)):
    from app.models.feature_models import TechnicalFeatureRow
    sym = symbol.strip().upper()
    with get_db_session() as session:
        rows = (
            session.query(TechnicalFeatureRow)
            .filter_by(symbol=sym)
            .order_by(TechnicalFeatureRow.timestamp_utc.desc())
            .limit(min(max(1, limit), 200))
            .all()
        )
        return {
            'symbol': sym,
            'count': len(rows),
            'rows': [{'timestamp_utc': r.timestamp_utc.isoformat(), 'version': r.feature_version, 'values': r.values_json} for r in rows],
        }


@app.get('/api/features/market-context')
def features_market_context(limit: int = 20, caller: str = Depends(require_worker_or_admin)):
    from app.models.feature_models import MarketFeatureRow
    with get_db_session() as session:
        rows = session.query(MarketFeatureRow).order_by(MarketFeatureRow.timestamp_utc.desc()).limit(min(max(1, limit), 200)).all()
        return {'count': len(rows), 'rows': [{'timestamp_utc': r.timestamp_utc.isoformat(), 'values': r.values_json} for r in rows]}


@app.get('/api/features/cross-sectional')
def features_cross_sectional(caller: str = Depends(require_worker_or_admin)):
    from app.models.feature_models import MarketFeatureRow
    with get_db_session() as session:
        latest = session.query(MarketFeatureRow).order_by(MarketFeatureRow.timestamp_utc.desc()).first()
        return {'timestamp_utc': latest.timestamp_utc.isoformat() if latest else None, 'snapshot': latest.values_json if latest else {}}


@app.get('/api/features/dataset-status')
def features_dataset_status(caller: str = Depends(require_worker_or_admin)):
    import json as _json
    ds_root = os.environ.get('DATASET_DIR') or os.path.join('data', 'datasets')
    snapshots = []
    if os.path.isdir(ds_root):
        for entry in sorted(os.listdir(ds_root)):
            mp = os.path.join(ds_root, entry, 'manifest.json')
            if os.path.exists(mp):
                with open(mp, 'r', encoding='utf-8') as f:
                    snapshots.append(_json.load(f))
    return {'snapshots_count': len(snapshots), 'snapshots': snapshots}


@app.get('/api/features/validation-report')
def features_validation_report(caller: str = Depends(require_worker_or_admin)):
    with get_db_session() as session:
        row = session.query(SystemHealth).filter_by(component='feature_pipeline').first()
        return {'status': row.status if row else 'NOT_RUN', 'report': row.metadata_json if row else {}}


@app.get('/api/features/label-status')
def features_label_status(caller: str = Depends(require_worker_or_admin)):
    from app.models.feature_models import TrainingLabelRow
    with get_db_session() as session:
        counts = dict(session.query(TrainingLabelRow.horizon, func.count(TrainingLabelRow.id)).group_by(TrainingLabelRow.horizon).all())
        return {'horizons': counts, 'total_labels': sum(counts.values())}
