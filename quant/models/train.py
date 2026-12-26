"""
Reproducible Phase 4 Training & Evaluation Runner.
Compares baselines, Logistic Regression, Ridge Regression, LightGBM (direction + Q10/Q50/Q90),
and Random Forest across 1h/2h/3h horizons using purged chronological walk-forward splits.
Never auto-promotes models based on training score; saves artifacts + SHA-256 checksums.
"""
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from typing import Any

import joblib
import numpy as np

from quant.models.baselines import HistoricalFrequencyBaseline, MajorityClassBaseline, ZeroReturnBaseline
from quant.models.calibration import TemperatureCalibrator
from quant.models.config import HORIZONS, MAX_HORIZON_BARS
from quant.models.dataset import encode_design_matrix, load_research_dataset, select_feature_columns
from quant.models.gbdt import LightGBMDirectionModel, LightGBMQuantileModel, RandomForestDirectionModel
from quant.models.linear import LogisticDirectionModel, RidgeReturnModel
from quant.models.validation import (
    evaluate_direction,
    evaluate_quantiles,
    evaluate_trading_expectancy,
    purged_chronological_splits,
)


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            h.update(chunk)
    return h.hexdigest()


def run_training_experiment(
    features_path: str = 'data/datasets/nifty50_v1/features.parquet',
    labels_path: str = 'data/datasets/nifty50_v1/labels.parquet',
    dataset_version: str = 'nifty50_v1',
    artifact_root: str = 'data/models',
    horizons: tuple[str, ...] = ('1h', '2h', '3h'),
) -> dict[str, Any]:
    t0 = time.monotonic()
    os.makedirs(artifact_root, exist_ok=True)
    report: dict[str, Any] = {
        'dataset_version': dataset_version,
        'generated_at_utc': datetime.now(timezone.utc).isoformat(),
        'purge_bars': MAX_HORIZON_BARS,
        'horizons': {},
    }

    for h in horizons:
        df = load_research_dataset(features_path, labels_path, horizon=h)
        splits = purged_chronological_splits(df, n_splits=1, purge_bars=HORIZONS[h])
        if not splits:
            report['horizons'][h] = {'error': 'Insufficient timestamps for purged chronological split'}
            continue

        tr_idx, va_idx, te_idx = splits[0]
        train_df, val_df, test_df = df.iloc[tr_idx], df.iloc[va_idx], df.iloc[te_idx]

        # Strict feature selection & preprocessing fitted ONLY on train_df
        num_cols, cat_cols, dropped = select_feature_columns(train_df, max_null_pct=0.25)
        X_tr, cats, meds = encode_design_matrix(train_df, num_cols, cat_cols)
        X_va, _, _ = encode_design_matrix(val_df, num_cols, cat_cols, cats, meds)
        X_te, _, _ = encode_design_matrix(test_df, num_cols, cat_cols, cats, meds)

        y_tr_c, y_va_c, y_te_c = train_df['y_class'].to_numpy(), val_df['y_class'].to_numpy(), test_df['y_class'].to_numpy()
        y_tr_r, y_va_r, y_te_r = train_df['future_return'].to_numpy(), val_df['future_return'].to_numpy(), test_df['future_return'].to_numpy()

        dir_models = [
            MajorityClassBaseline(),
            HistoricalFrequencyBaseline(),
            LogisticDirectionModel(),
            LightGBMDirectionModel(),
            RandomForestDirectionModel(),
        ]
        dir_results: dict[str, Any] = {}
        all_dir_models: dict[str, tuple[Any, Any]] = {}
        best_dir_name = None
        best_val_ll = float('inf')
        best_bundle = None

        for m in dir_models:
            mt0 = time.monotonic()
            m.fit(X_tr, y_tr_c)
            p_va_raw = m.predict_proba(X_va)
            p_te_raw = m.predict_proba(X_te)

            cal = TemperatureCalibrator().fit(p_va_raw, y_va_c)
            p_va = cal.transform(p_va_raw)
            p_te = cal.transform(p_te_raw)

            val_metrics = evaluate_direction(y_va_c, p_va)
            test_metrics = evaluate_direction(y_te_c, p_te)
            exp_test = evaluate_trading_expectancy(y_te_r, p_te, prob_threshold=0.55)
            fi = m.feature_importance(list(X_tr.columns), top_k=12) if hasattr(m, 'feature_importance') else []

            all_dir_models[m.name] = (m, cal)
            dir_results[m.name] = {
                'algorithm': m.algorithm,
                'train_time_ms': round((time.monotonic() - mt0) * 1000.0, 1),
                'temperature': round(cal.temperature, 4),
                'val_raw_log_loss': evaluate_direction(y_va_c, p_va_raw)['log_loss'],
                'val_metrics': val_metrics,
                'test_metrics': test_metrics,
                'test_expectancy': exp_test,
                'top_features': fi,
            }
            if val_metrics['log_loss'] < best_val_ll:
                best_val_ll = val_metrics['log_loss']
                best_dir_name = m.name
                best_bundle = (m, cal)

        reg_models = [ZeroReturnBaseline(), RidgeReturnModel(), LightGBMQuantileModel()]
        reg_results: dict[str, Any] = {}
        all_reg_models: dict[str, Any] = {}
        best_reg_name = None
        best_val_mae = float('inf')
        best_reg = None

        for rm in reg_models:
            rt0 = time.monotonic()
            rm.fit(X_tr, y_tr_r)
            all_reg_models[rm.name] = rm
            q_va = rm.predict_quantiles(X_va)
            q_te = rm.predict_quantiles(X_te)
            vm = evaluate_quantiles(y_va_r, q_va)
            tm = evaluate_quantiles(y_te_r, q_te)
            reg_results[rm.name] = {
                'algorithm': rm.algorithm,
                'train_time_ms': round((time.monotonic() - rt0) * 1000.0, 1),
                'val_metrics': vm,
                'test_metrics': tm,
            }
            if vm['mae'] < best_val_mae:
                best_val_mae = vm['mae']
                best_reg_name = rm.name
                best_reg = rm

        # Serialize best direction + quantile bundle (status = VALIDATION, never auto-PRODUCTION)
        bundle_path = os.path.join(artifact_root, f'bundle_{h}_{dataset_version}.joblib')
        joblib.dump({
            'horizon': h,
            'dataset_version': dataset_version,
            'feature_version': 'v1.0.0',
            'model_version': 'phase4-v1',
            'num_cols': num_cols,
            'cat_cols': cat_cols,
            'cat_categories': cats,
            'medians': meds,
            'direction_model': best_bundle[0],
            'calibrator': best_bundle[1],
            'quantile_model': best_reg,
            'direction_model_name': best_dir_name,
            'quantile_model_name': best_reg_name,
            'all_direction_models': all_dir_models,
            'all_quantile_models': all_reg_models,
        }, bundle_path)
        checksum = _sha256_file(bundle_path)

        report['horizons'][h] = {
            'rows': {'train': int(len(train_df)), 'val': int(len(val_df)), 'test': int(len(test_df))},
            'features_selected': len(num_cols) + len(cat_cols),
            'features_dropped': {k: len(v) for k, v in dropped.items()},
            'best_direction_by_val_logloss': best_dir_name,
            'best_quantile_by_val_mae': best_reg_name,
            'direction_models': dir_results,
            'quantile_models': reg_results,
            'artifact': {
                'path': bundle_path,
                'sha256': checksum,
                'size_bytes': os.path.getsize(bundle_path),
                'status': 'VALIDATION',
            },
        }

    report['total_duration_s'] = round(time.monotonic() - t0, 2)
    out_json = os.path.join(artifact_root, f'evaluation_{dataset_version}.json')
    with open(out_json, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2)
    report['report_path'] = out_json
    return report


if __name__ == '__main__':
    res = run_training_experiment()
    print('Training complete in', res['total_duration_s'], 's ->', res['report_path'])
