"""
Publish Phase 4 model registry, evaluation metrics, and latest Nifty 50 predictions
to the configured SQLAlchemy database (Neon PostgreSQL in production).
Lightweight Vercel Flask routes then read directly from Neon with zero ML dependencies.
"""
import json
import os
from datetime import datetime, timezone
from decimal import Decimal

import pandas as pd
from dotenv import load_dotenv

load_dotenv(override=False)

from app import create_app, db  # noqa: E402
from app.models.ml_models import (  # noqa: E402
    ModelArtifactRow,
    ModelEvaluationResultRow,
    ModelPredictionRow,
    ModelRegistryRow,
)
from quant.models.predictor import QuantPredictor  # noqa: E402


def publish_phase4_snapshot(
    features_path: str = 'data/datasets/nifty50_v1/features.parquet',
    eval_json_path: str = 'data/models/evaluation_nifty50_v1.json',
    dataset_version: str = 'nifty50_v1',
) -> dict:
    if not os.path.exists(eval_json_path):
        raise FileNotFoundError(f'Evaluation file not found: {eval_json_path}')

    with open(eval_json_path, 'r', encoding='utf-8') as f:
        eval_data = json.load(f)

    feat_df = pd.read_parquet(features_path)
    feat_df['timestamp_utc'] = pd.to_datetime(feat_df['timestamp_utc'], utc=True)
    # Count unique IST trading days represented in the dataset
    ist_days = int(feat_df['timestamp_utc'].dt.tz_convert('Asia/Kolkata').dt.date.nunique())
    latest_df = feat_df.sort_values('timestamp_utc').groupby('symbol').tail(1).reset_index(drop=True)

    predictor = QuantPredictor()
    preds = predictor.predict_batch(latest_df, dataset_version=dataset_version)

    flask_app = create_app()
    saved_models = 0
    saved_evals = 0
    saved_preds = 0

    with flask_app.app_context():
        for horizon, info in eval_data.get('horizons', {}).items():
            if 'error' in info:
                continue
            model_id = f'phase4-{horizon}-{dataset_version}'
            best_dir = info.get('best_direction_by_val_logloss')
            best_reg = info.get('best_quantile_by_val_mae')
            dir_info = info.get('direction_models', {}).get(best_dir, {})
            art = info.get('artifact', {})

            row = db.session.get(ModelRegistryRow, model_id)
            if row is None:
                row = ModelRegistryRow(model_id=model_id)
                db.session.add(row)
            row.model_name = f'{best_dir} + {best_reg}'
            row.algorithm = str(dir_info.get('algorithm', best_dir))
            row.horizon = horizon
            row.dataset_version = dataset_version
            row.feature_version = 'v1.0.0'
            row.params_json = {
                'trading_days': ist_days,
                'features_selected': info.get('features_selected'),
                'rows': info.get('rows'),
                'best_direction': best_dir,
                'best_quantile': best_reg,
            }
            row.val_metrics_json = dir_info.get('val_metrics')
            row.test_metrics_json = dir_info.get('test_metrics')
            row.calibration_json = {'temperature': dir_info.get('temperature')}
            row.artifact_uri = art.get('path')
            row.status = 'VALIDATION'
            row.approval_status = 'PRACTICE_ONLY'
            row.software_version = 'phase4-v1'
            saved_models += 1

            # Artifact checksum record (idempotent by model_id + sha256)
            if art.get('sha256'):
                exists_art = ModelArtifactRow.query.filter_by(
                    model_id=model_id, sha256_checksum=art['sha256']
                ).first()
                if exists_art is None:
                    db.session.add(ModelArtifactRow(
                        model_id=model_id,
                        artifact_path=art.get('path', ''),
                        sha256_checksum=art['sha256'],
                        size_bytes=int(art.get('size_bytes', 0)),
                    ))

            # Replace evaluation comparison snapshot for this model_id cleanly
            ModelEvaluationResultRow.query.filter_by(model_id=model_id).delete()
            db.session.add(ModelEvaluationResultRow(
                model_id=model_id,
                split_name='comparison',
                horizon=horizon,
                metrics_json={
                    'trading_days': ist_days,
                    'rows': info.get('rows'),
                    'direction_models': info.get('direction_models'),
                    'quantile_models': info.get('quantile_models'),
                    'best_direction': best_dir,
                    'best_quantile': best_reg,
                },
            ))
            saved_evals += 1

        db.session.flush()

        # Upsert latest predictions (idempotent on symbol + timestamp + horizon + model_id)
        for pred_obj in preds:
            p = pred_obj.to_dict() if hasattr(pred_obj, 'to_dict') else dict(pred_obj)
            h = p['horizon']
            model_id = f'phase4-{h}-{dataset_version}'
            ts = pd.to_datetime(p['timestamp_utc'], utc=True).to_pydatetime()
            existing = ModelPredictionRow.query.filter_by(
                symbol=p['symbol'],
                timestamp_utc=ts,
                horizon=h,
                model_id=model_id,
            ).first()
            if existing is None:
                existing = ModelPredictionRow(
                    symbol=p['symbol'],
                    timestamp_utc=ts,
                    horizon=h,
                    model_id=model_id,
                )
                db.session.add(existing)
            existing.sector = str(p.get('sector', 'Other'))
            existing.reference_price = Decimal(str(round(float(p['reference_price']), 4)))
            existing.prob_down = float(p['prob_down'])
            existing.prob_neutral = float(p['prob_neutral'])
            existing.prob_up = float(p['prob_up'])
            existing.predicted_direction = str(p['predicted_direction'])
            existing.q10_return = float(p['q10_return'])
            existing.q50_return = float(p['q50_return'])
            existing.q90_return = float(p['q90_return'])
            existing.q10_price = Decimal(str(round(float(p['q10_price']), 4)))
            existing.q50_price = Decimal(str(round(float(p['q50_price']), 4)))
            existing.q90_price = Decimal(str(round(float(p['q90_price']), 4)))
            existing.model_version = str(p.get('model_version', 'phase4-v1'))
            existing.feature_version = str(p.get('feature_version', 'v1.0.0'))
            existing.data_quality_status = str(p.get('data_quality_status', 'VALID'))
            existing.decision_status = str(p['decision_status'])
            existing.no_trade_reason = p.get('no_trade_reason')
            saved_preds += 1

        db.session.commit()

    return {
        'published_at_utc': datetime.now(timezone.utc).isoformat(),
        'dataset_version': dataset_version,
        'trading_days': ist_days,
        'models_saved': saved_models,
        'evaluations_saved': saved_evals,
        'predictions_saved': saved_preds,
    }


if __name__ == '__main__':
    summary = publish_phase4_snapshot()
    print(json.dumps(summary, indent=2))
