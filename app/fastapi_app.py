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


# ==============================================================================
# PHASE 4: AI MODEL & PREDICTION ENDPOINTS (AUTH-PROTECTED)
# ==============================================================================

@app.get('/api/models/health')
def models_health(caller: str = Depends(require_worker_or_admin)):
    art_dir = os.environ.get('MODEL_ARTIFACT_DIR', os.path.join('data', 'models'))
    artifacts = sorted(f for f in os.listdir(art_dir) if f.endswith('.joblib')) if os.path.isdir(art_dir) else []
    return {'status': 'OK' if artifacts else 'NO_ARTIFACTS', 'artifacts_count': len(artifacts), 'artifacts': artifacts}


@app.get('/api/models/registry')
def models_registry(caller: str = Depends(require_worker_or_admin)):
    from app.models.ml_models import ModelRegistryRow
    with get_db_session() as session:
        rows = session.query(ModelRegistryRow).order_by(ModelRegistryRow.created_at.desc()).all()
        return {
            'count': len(rows),
            'models': [
                {
                    'model_id': r.model_id, 'name': r.model_name, 'algorithm': r.algorithm,
                    'horizon': r.horizon, 'status': r.status, 'approval_status': r.approval_status,
                    'dataset_version': r.dataset_version, 'feature_version': r.feature_version,
                    'val_metrics': r.val_metrics_json, 'test_metrics': r.test_metrics_json,
                }
                for r in rows
            ],
        }


@app.get('/api/models/versions')
def models_versions(caller: str = Depends(require_worker_or_admin)):
    return models_registry(caller=caller)


@app.get('/api/models/performance')
def models_performance(dataset_version: str = 'nifty50_v1', caller: str = Depends(require_worker_or_admin)):
    import json as _json
    path = os.path.join(os.environ.get('MODEL_ARTIFACT_DIR', os.path.join('data', 'models')), f'evaluation_{dataset_version}.json')
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail='Evaluation report not found')
    with open(path, 'r', encoding='utf-8') as f:
        return _json.load(f)


@app.get('/api/models/training-runs')
def models_training_runs(caller: str = Depends(require_worker_or_admin)):
    from app.models.ml_models import ModelTrainingRunRow
    with get_db_session() as session:
        rows = session.query(ModelTrainingRunRow).order_by(ModelTrainingRunRow.started_at.desc()).limit(50).all()
        return {'count': len(rows), 'runs': [{'run_id': r.run_id, 'horizon': r.horizon, 'status': r.status, 'duration_ms': r.duration_ms} for r in rows]}


@app.get('/api/predictions/latest')
def predictions_latest(horizon: Optional[str] = None, limit: int = 100, caller: str = Depends(require_worker_or_admin)):
    from app.models.ml_models import ModelPredictionRow
    with get_db_session() as session:
        q = session.query(ModelPredictionRow)
        if horizon:
            q = q.filter_by(horizon=horizon)
        rows = q.order_by(ModelPredictionRow.timestamp_utc.desc()).limit(min(max(1, limit), 300)).all()
        return {
            'count': len(rows),
            'predictions': [
                {
                    'symbol': r.symbol, 'sector': r.sector, 'horizon': r.horizon,
                    'timestamp_utc': r.timestamp_utc.isoformat(),
                    'reference_price': float(r.reference_price),
                    'prob_down': r.prob_down, 'prob_neutral': r.prob_neutral, 'prob_up': r.prob_up,
                    'predicted_direction': r.predicted_direction,
                    'q10_return': r.q10_return, 'q50_return': r.q50_return, 'q90_return': r.q90_return,
                    'q10_price': float(r.q10_price), 'q50_price': float(r.q50_price), 'q90_price': float(r.q90_price),
                    'decision_status': r.decision_status, 'no_trade_reason': r.no_trade_reason,
                    'model_id': r.model_id, 'model_version': r.model_version,
                }
                for r in rows
            ],
        }


@app.get('/api/predictions/{symbol}')
def predictions_for_symbol(symbol: str, caller: str = Depends(require_worker_or_admin)):
    from app.models.ml_models import ModelPredictionRow
    sym = symbol.strip().upper()
    with get_db_session() as session:
        rows = session.query(ModelPredictionRow).filter_by(symbol=sym).order_by(ModelPredictionRow.timestamp_utc.desc()).limit(9).all()
        return {'symbol': sym, 'count': len(rows), 'predictions': [{'horizon': r.horizon, 'direction': r.predicted_direction, 'prob_up': r.prob_up, 'prob_neutral': r.prob_neutral, 'prob_down': r.prob_down, 'q10_price': float(r.q10_price), 'q50_price': float(r.q50_price), 'q90_price': float(r.q90_price), 'decision': r.decision_status, 'reason': r.no_trade_reason} for r in rows]}


@app.get('/api/predictions/{symbol}/history')
def predictions_symbol_history(symbol: str, limit: int = 50, caller: str = Depends(require_worker_or_admin)):
    from app.models.ml_models import ModelPredictionRow
    sym = symbol.strip().upper()
    with get_db_session() as session:
        rows = session.query(ModelPredictionRow).filter_by(symbol=sym).order_by(ModelPredictionRow.timestamp_utc.desc()).limit(min(max(1, limit), 200)).all()
        return {'symbol': sym, 'count': len(rows), 'history': [{'timestamp_utc': r.timestamp_utc.isoformat(), 'horizon': r.horizon, 'direction': r.predicted_direction, 'decision': r.decision_status, 'q50_return': r.q50_return} for r in rows]}


@app.get('/api/predictions/market-overview')
def predictions_market_overview(horizon: str = '1h', caller: str = Depends(require_worker_or_admin)):
    from app.models.ml_models import ModelPredictionRow
    with get_db_session() as session:
        rows = session.query(ModelPredictionRow).filter_by(horizon=horizon).order_by(ModelPredictionRow.timestamp_utc.desc()).limit(50).all()
        up = sum(1 for r in rows if r.decision_status == 'UP_CANDIDATE')
        dn = sum(1 for r in rows if r.decision_status == 'DOWN_CANDIDATE')
        nt = sum(1 for r in rows if r.decision_status == 'NO_TRADE')
        return {'horizon': horizon, 'evaluated': len(rows), 'up_candidates': up, 'down_candidates': dn, 'no_trade': nt}


@app.get('/api/predictions/no-trade')
def predictions_no_trade(limit: int = 50, caller: str = Depends(require_worker_or_admin)):
    from app.models.ml_models import ModelPredictionRow
    with get_db_session() as session:
        rows = session.query(ModelPredictionRow).filter_by(decision_status='NO_TRADE').order_by(ModelPredictionRow.timestamp_utc.desc()).limit(min(max(1, limit), 200)).all()
        return {'count': len(rows), 'items': [{'symbol': r.symbol, 'horizon': r.horizon, 'reason': r.no_trade_reason} for r in rows]}


@app.get('/api/predictions/performance')
def predictions_performance(caller: str = Depends(require_worker_or_admin)):
    from app.models.ml_models import PredictionOutcomeRow
    with get_db_session() as session:
        rows = session.query(PredictionOutcomeRow).all()
        n = len(rows)
        if n == 0:
            return {'verified_count': 0, 'direction_accuracy': 0.0, 'q10_q90_coverage': 0.0}
        return {
            'verified_count': n,
            'direction_accuracy': round(sum(1 for r in rows if r.direction_correct) / n, 4),
            'q10_q90_coverage': round(sum(1 for r in rows if r.in_q10_q90_band) / n, 4),
            'mean_abs_error': round(sum(float(r.abs_error) for r in rows) / n, 6),
        }


@app.post('/api/models/train')
def models_train_trigger(caller: str = Depends(require_worker_or_admin)):
    from quant.models.train import run_training_experiment
    res = run_training_experiment()
    return {'triggered_by': caller, 'status': 'COMPLETED', 'total_duration_s': res['total_duration_s'], 'report_path': res['report_path']}


@app.post('/api/models/validate')
def models_validate_trigger(caller: str = Depends(require_worker_or_admin)):
    return models_performance(caller=caller)


@app.post('/api/models/promote')
def models_promote_trigger(model_id: str, caller: str = Depends(require_worker_or_admin)):
    from app.models.ml_models import ModelRegistryRow
    with get_db_session() as session:
        row = session.query(ModelRegistryRow).filter_by(model_id=model_id).first()
        if not row:
            raise HTTPException(status_code=404, detail='Model not found')
        row.status = 'APPROVED'
        row.approval_status = 'APPROVED'
    return {'promoted_by': caller, 'model_id': model_id, 'status': 'APPROVED'}


# ==============================================================================
# PHASE 5: PREDICTION INTELLIGENCE & ADAPTIVE AI APIS (AUTH-PROTECTED)
# ==============================================================================

@app.get('/api/intelligence/overview')
def intelligence_overview(caller: str = Depends(require_worker_or_admin)):
    from app.models.intelligence_models import MarketRegimeHistoryRow, ModelHealthHistoryRow, OpportunityRankingRow
    with get_db_session() as session:
        reg = session.query(MarketRegimeHistoryRow).order_by(MarketRegimeHistoryRow.timestamp_utc.desc()).first()
        hl = session.query(ModelHealthHistoryRow).order_by(ModelHealthHistoryRow.checked_at.desc()).limit(3).all()
        opps_1h = session.query(OpportunityRankingRow).filter_by(horizon='1h').order_by(OpportunityRankingRow.timestamp_utc.desc()).limit(50).all()
        return {
            'regime': {'regime': reg.regime, 'confidence': reg.confidence, 'reason': reg.reason} if reg else {'regime': 'TRANSITION', 'confidence': 0.0},
            'health': [{'horizon': h.horizon, 'status': h.status, 'max_psi': h.max_psi} for h in hl],
            'counts_1h': {
                'bullish': sum(1 for o in opps_1h if o.decision_status == 'UP_CANDIDATE'),
                'bearish': sum(1 for o in opps_1h if o.decision_status == 'DOWN_CANDIDATE'),
                'no_trade': sum(1 for o in opps_1h if o.decision_status == 'NO_TRADE'),
            },
        }


@app.get('/api/intelligence/regime')
def intelligence_regime(caller: str = Depends(require_worker_or_admin)):
    from app.models.intelligence_models import MarketRegimeHistoryRow
    with get_db_session() as session:
        reg = session.query(MarketRegimeHistoryRow).order_by(MarketRegimeHistoryRow.timestamp_utc.desc()).first()
        if not reg:
            return {'regime': 'TRANSITION', 'confidence': 0.0, 'features': {}, 'version': 'regime-rules-v1'}
        return {'timestamp_utc': reg.timestamp_utc.isoformat(), 'regime': reg.regime, 'confidence': reg.confidence, 'reason': reg.reason, 'features': reg.features_json, 'version': reg.version}


@app.get('/api/intelligence/regime/history')
def intelligence_regime_history(limit: int = 50, caller: str = Depends(require_worker_or_admin)):
    from app.models.intelligence_models import MarketRegimeHistoryRow
    with get_db_session() as session:
        rows = session.query(MarketRegimeHistoryRow).order_by(MarketRegimeHistoryRow.timestamp_utc.desc()).limit(min(max(1, limit), 200)).all()
        return {'count': len(rows), 'history': [{'timestamp_utc': r.timestamp_utc.isoformat(), 'regime': r.regime, 'confidence': r.confidence} for r in rows]}


@app.get('/api/intelligence/ensemble')
def intelligence_ensemble(caller: str = Depends(require_worker_or_admin)):
    from app.models.intelligence_models import EnsembleRegistryRow, EnsembleWeightRow
    with get_db_session() as session:
        regs = session.query(EnsembleRegistryRow).all()
        out = []
        for e in regs:
            ws = session.query(EnsembleWeightRow).filter_by(ensemble_id=e.ensemble_id).all()
            out.append({'ensemble_id': e.ensemble_id, 'horizon': e.horizon, 'method': e.method, 'status': e.status, 'weights': {w.model_name: w.weight for w in ws}})
        return {'count': len(out), 'ensembles': out}


@app.get('/api/intelligence/ensemble/performance')
def intelligence_ensemble_performance(caller: str = Depends(require_worker_or_admin)):
    from app.models.intelligence_models import EnsembleEvaluationResultRow
    with get_db_session() as session:
        rows = session.query(EnsembleEvaluationResultRow).order_by(EnsembleEvaluationResultRow.horizon.asc()).all()
        return {'count': len(rows), 'results': [{'horizon': r.horizon, 'strategy': r.strategy_name, 'metrics': r.metrics_json} for r in rows]}


@app.get('/api/intelligence/quality')
def intelligence_quality(limit: int = 50, caller: str = Depends(require_worker_or_admin)):
    from app.models.intelligence_models import PredictionQualityHistoryRow
    with get_db_session() as session:
        rows = session.query(PredictionQualityHistoryRow).order_by(PredictionQualityHistoryRow.timestamp_utc.desc()).limit(min(max(1, limit), 200)).all()
        return {'count': len(rows), 'items': [{'symbol': r.symbol, 'horizon': r.horizon, 'quality_score': r.quality_score, 'band': r.quality_band, 'agreement': r.agreement_score, 'disagreement': r.disagreement_level} for r in rows]}


@app.get('/api/intelligence/opportunities')
def intelligence_opportunities(horizon: str = '1h', limit: int = 50, caller: str = Depends(require_worker_or_admin)):
    from app.models.intelligence_models import OpportunityRankingRow
    with get_db_session() as session:
        rows = session.query(OpportunityRankingRow).filter_by(horizon=horizon).order_by(OpportunityRankingRow.timestamp_utc.desc(), OpportunityRankingRow.rank.asc()).limit(min(max(1, limit), 100)).all()
        return {'horizon': horizon, 'count': len(rows), 'opportunities': [{'rank': r.rank, 'symbol': r.symbol, 'sector': r.sector, 'direction': r.predicted_direction, 'prob_up': r.prob_up, 'prob_down': r.prob_down, 'q50_return': r.q50_return, 'net_return_est_pct': r.net_return_est_pct, 'quality_score': r.quality_score, 'agreement_score': r.agreement_score, 'decision_status': r.decision_status, 'reason_codes': r.reason_codes_json} for r in rows]}


@app.get('/api/intelligence/opportunities/{horizon}')
def intelligence_opportunities_by_horizon(horizon: str, caller: str = Depends(require_worker_or_admin)):
    if horizon in ('1h', '2h', '3h'):
        return intelligence_opportunities(horizon=horizon, caller=caller)
    from app.models.intelligence_models import OpportunityRankingRow
    sym = horizon.strip().upper()
    with get_db_session() as session:
        rows = session.query(OpportunityRankingRow).filter_by(symbol=sym).order_by(OpportunityRankingRow.timestamp_utc.desc()).limit(9).all()
        return {'symbol': sym, 'count': len(rows), 'items': [{'horizon': r.horizon, 'rank': r.rank, 'quality_score': r.quality_score, 'decision_status': r.decision_status, 'reason_codes': r.reason_codes_json} for r in rows]}


@app.get('/api/intelligence/no-trade')
def intelligence_no_trade(limit: int = 50, caller: str = Depends(require_worker_or_admin)):
    from app.models.intelligence_models import OpportunityRankingRow
    with get_db_session() as session:
        rows = session.query(OpportunityRankingRow).filter_by(decision_status='NO_TRADE').order_by(OpportunityRankingRow.timestamp_utc.desc()).limit(min(max(1, limit), 200)).all()
        return {'count': len(rows), 'items': [{'symbol': r.symbol, 'horizon': r.horizon, 'reason_codes': r.reason_codes_json} for r in rows]}


@app.get('/api/intelligence/model-health')
def intelligence_model_health(caller: str = Depends(require_worker_or_admin)):
    from app.models.intelligence_models import ModelHealthHistoryRow
    with get_db_session() as session:
        rows = session.query(ModelHealthHistoryRow).order_by(ModelHealthHistoryRow.checked_at.desc()).limit(15).all()
        return {'count': len(rows), 'history': [{'horizon': r.horizon, 'status': r.status, 'max_psi': r.max_psi, 'sample_count': r.sample_count, 'details': r.details_json} for r in rows]}


@app.get('/api/intelligence/model-drift')
def intelligence_model_drift(caller: str = Depends(require_worker_or_admin)):
    return intelligence_model_health(caller=caller)


@app.get('/api/intelligence/prediction-accountability')
def intelligence_accountability(caller: str = Depends(require_worker_or_admin)):
    return predictions_performance(caller=caller)


@app.get('/api/intelligence/performance-comparison')
def intelligence_perf_comparison(caller: str = Depends(require_worker_or_admin)):
    return intelligence_ensemble_performance(caller=caller)


# ==============================================================================
# PHASE 6: FORECAST ACCOUNTABILITY, MONITORING, LEARNING & GOVERNANCE APIS
# ==============================================================================

@app.get('/api/accountability/overview')
def accountability_overview(caller: str = Depends(require_worker_or_admin)):
    from app.models.ml_models import ModelPredictionRow, PredictionOutcomeRow
    with get_db_session() as session:
        total = session.query(func.count(ModelPredictionRow.id)).scalar() or 0
        completed = session.query(func.count(PredictionOutcomeRow.prediction_id)).scalar() or 0
        return {
            'total_predictions': total,
            'completed_outcomes': completed,
            'pending_outcomes': max(0, total - completed),
            'status': 'SUFFICIENT' if completed >= 30 else 'INSUFFICIENT_DATA',
        }


@app.get('/api/accountability/predictions')
def accountability_predictions(limit: int = 50, caller: str = Depends(require_worker_or_admin)):
    return predictions_latest(limit=limit, caller=caller)


@app.get('/api/accountability/outcomes')
def accountability_outcomes(limit: int = 50, caller: str = Depends(require_worker_or_admin)):
    from app.models.ml_models import PredictionOutcomeRow
    with get_db_session() as session:
        rows = session.query(PredictionOutcomeRow).order_by(PredictionOutcomeRow.verified_at.desc()).limit(min(max(1, limit), 200)).all()
        return {'count': len(rows), 'outcomes': [{'prediction_id': r.prediction_id, 'actual_return': r.actual_return, 'actual_direction': r.actual_direction, 'direction_correct': r.direction_correct, 'in_q10_q90_band': r.in_q10_q90_band, 'abs_error': r.abs_error} for r in rows]}


@app.get('/api/accountability/performance')
def accountability_performance(caller: str = Depends(require_worker_or_admin)):
    return predictions_performance(caller=caller)


@app.get('/api/monitoring/model-health')
def monitoring_model_health(caller: str = Depends(require_worker_or_admin)):
    return intelligence_model_health(caller=caller)


@app.get('/api/monitoring/drift')
def monitoring_drift(caller: str = Depends(require_worker_or_admin)):
    from app.models.accountability_models import ModelDriftEventRow
    with get_db_session() as session:
        rows = session.query(ModelDriftEventRow).order_by(ModelDriftEventRow.detected_at.desc()).limit(50).all()
        return {'count': len(rows), 'events': [{'horizon': r.horizon, 'drift_type': r.drift_type, 'metric': r.metric_name, 'value': r.metric_value, 'severity': r.severity} for r in rows]}


@app.get('/api/learning/status')
def learning_status(caller: str = Depends(require_worker_or_admin)):
    from app.models.accountability_models import RetrainingRequestRow, ModelPromotionHistoryRow
    with get_db_session() as session:
        return {
            'auto_promote_enabled': False,
            'retraining_requests': session.query(func.count(RetrainingRequestRow.id)).scalar() or 0,
            'promotion_decisions': session.query(func.count(ModelPromotionHistoryRow.id)).scalar() or 0,
        }


@app.post('/api/learning/retraining-requests')
def create_retraining_request(horizon: str = '1h', reason: str = 'MANUAL_REVIEW', caller: str = Depends(require_worker_or_admin)):
    from app.models.accountability_models import RetrainingRequestRow, AccountabilityAuditLogRow
    with get_db_session() as session:
        req = RetrainingRequestRow(horizon=horizon, trigger_reason=reason, status='PENDING', requested_by=caller)
        session.add(req)
        session.add(AccountabilityAuditLogRow(event_type='RETRAINING_REQUESTED', actor=caller, details_json={'horizon': horizon, 'reason': reason}))
        session.flush()
        return {'id': req.id, 'horizon': horizon, 'status': 'PENDING', 'auto_promote': False}


@app.get('/api/paper/performance')
def paper_performance(caller: str = Depends(require_worker_or_admin)):
    from app.models.accountability_models import PaperTradeRecordRow
    from quant.accountability.paper_tracker import PaperPerformanceTracker
    with get_db_session() as session:
        rows = session.query(PaperTradeRecordRow).all()
        trades = [{'gross_pnl': r.gross_pnl, 'transaction_costs': r.transaction_costs, 'net_pnl': r.net_pnl} for r in rows]
    return PaperPerformanceTracker().summarize_portfolio(trades)
