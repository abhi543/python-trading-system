"""
Phase 14 Multi-Horizon Training, Purged Walk-Forward Validation & Snapshot Generator.

Evaluates 4 independent forecasting pipelines:
- Forecast_30M (6 × 5m bars)
- Forecast_1H  (12 × 5m bars)
- Forecast_2H  (24 × 5m bars)
- Forecast_3H  (36 × 5m bars)

Benchmarks against 3 simple baselines:
1. no_change (predict 0% return, NEUTRAL-prior probabilities)
2. historical_mean (train-split mean return & empirical class frequencies)
3. simple_momentum (sign/scale of recent 6-bar return)

Candidate ML models (evaluated independently per horizon):
- ridge_logistic (Ridge regression + LogisticRegression direction)
- hist_gbdt (HistGradientBoostingRegressor + HistGradientBoostingClassifier)
- random_forest (RandomForestRegressor + RandomForestClassifier, compact)

All splits are strictly chronological with a purge gap == horizon_bars.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from quant.forecasting.calibration import (
    calibrate_probabilities_chronological,
    evaluate_direction_metrics,
    evaluate_regression_and_intervals,
)
from quant.forecasting.config import (
    EXCLUDED_FEATURE_COLS,
    HORIZON_BARS,
    HORIZON_LABELS,
    IDX_TO_DIRECTION,
    ForecastConfig,
    format_prediction_record,
)
from quant.forecasting.monitor import evaluate_model_health
from quant.forecasting.targets import build_session_aware_horizon_targets, normalize_and_dedupe_candles
from quant.models.validation import purged_chronological_splits


def _select_feature_columns(df: pd.DataFrame) -> list[str]:
    """Select numeric, non-constant, <=20%-null feature columns safely."""
    num_cols = [
        c for c in df.columns
        if c not in EXCLUDED_FEATURE_COLS and pd.api.types.is_numeric_dtype(df[c])
    ]
    kept = []
    for c in num_cols:
        s = df[c]
        if float(s.isna().mean()) > 0.20:
            continue
        if s.nunique(dropna=True) <= 1:
            continue
        kept.append(c)
    return kept


def _baseline_predictions(
    train_y_ret: np.ndarray,
    train_y_cls: np.ndarray,
    X_mom: np.ndarray,
    n_rows: int,
    mom_std: float | None = None,
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Return {name: (probs[n,3], pred_ret[n])} for 3 simple baselines."""
    # Empirical class frequencies from train split only
    counts = np.bincount(train_y_cls, minlength=3).astype(float) + 1.0  # Laplace smooth
    freq = counts / counts.sum()
    mean_ret = float(np.mean(train_y_ret))

    # 1. no_change
    nc_probs = np.tile(np.array([0.25, 0.50, 0.25]), (n_rows, 1))
    nc_ret = np.zeros(n_rows)

    # 2. historical_mean
    hm_probs = np.tile(freq, (n_rows, 1))
    hm_ret = np.full(n_rows, mean_ret)

    # 3. simple_momentum (uses only past 5-bar/6-bar return if present; std fitted on train split)
    if mom_std is None:
        mom_std = float(np.nanstd(X_mom))
    mom_std = max(mom_std if np.isfinite(mom_std) else 0.0, 1e-4)
    z = np.clip(np.nan_to_num(X_mom, nan=0.0) / mom_std, -2.0, 2.0)
    p_up = np.clip(0.33 + 0.12 * z, 0.05, 0.85)
    p_dn = np.clip(0.33 - 0.12 * z, 0.05, 0.85)
    p_nt = np.clip(1.0 - p_up - p_dn, 0.05, 0.90)
    mom_probs = np.column_stack([p_dn, p_nt, p_up])
    mom_probs = mom_probs / mom_probs.sum(axis=1, keepdims=True)
    mom_ret = np.clip(np.nan_to_num(X_mom, nan=0.0) * 0.25, -0.02, 0.02)

    return {
        'baseline_no_change': (nc_probs, nc_ret),
        'baseline_historical_mean': (hm_probs, hm_ret),
        'baseline_simple_momentum': (mom_probs, mom_ret),
    }


def _build_ml_candidates() -> dict[str, tuple[Any, Any]]:
    """Create compact, Railway/laptop-friendly (classifier, regressor) pairs."""
    return {
        'ridge_logistic': (
            Pipeline([
                ('imp', SimpleImputer(strategy='median')),
                ('scl', StandardScaler()),
                ('clf', LogisticRegression(C=0.2, max_iter=300, class_weight='balanced', random_state=42)),
            ]),
            Pipeline([
                ('imp', SimpleImputer(strategy='median')),
                ('scl', StandardScaler()),
                ('reg', Ridge(alpha=100.0)),
            ]),
        ),
        'hist_gbdt': (
            HistGradientBoostingClassifier(
                max_iter=80, max_depth=4, learning_rate=0.05,
                l2_regularization=2.0, random_state=42,
            ),
            HistGradientBoostingRegressor(
                max_iter=80, max_depth=4, learning_rate=0.05,
                l2_regularization=2.0, random_state=42,
            ),
        ),
        'random_forest': (
            Pipeline([
                ('imp', SimpleImputer(strategy='median')),
                ('clf', RandomForestClassifier(
                    n_estimators=60, max_depth=6, min_samples_leaf=20,
                    class_weight='balanced_subsample', random_state=42, n_jobs=-1,
                )),
            ]),
            Pipeline([
                ('imp', SimpleImputer(strategy='median')),
                ('reg', RandomForestRegressor(
                    n_estimators=60, max_depth=6, min_samples_leaf=20,
                    random_state=42, n_jobs=-1,
                )),
            ]),
        ),
    }


def _align_probs(clf: Any, raw_probs: np.ndarray) -> np.ndarray:
    """Guarantee (N, 3) probability ordering [BEARISH=0, NEUTRAL=1, BULLISH=2]."""
    out = np.full((len(raw_probs), 3), 1e-6, dtype=float)
    for col_i, cls_label in enumerate(clf.classes_):
        idx = int(cls_label)
        if 0 <= idx < 3:
            out[:, idx] = raw_probs[:, col_i]
    return out / out.sum(axis=1, keepdims=True)


def run_multi_horizon_training(
    features_path: str | Path = 'data/datasets/nifty50_v1/features.parquet',
    output_path: str | Path = 'data/models/phase14_multi_horizon_summary.json',
    snapshot_path: str | Path | None = 'app/data/phase14_snapshot.json',
    cfg: ForecastConfig | None = None,
) -> dict[str, Any]:
    """Run full 4-horizon training, purged validation, calibration, and 50-stock scoring."""
    t0 = time.perf_counter()
    cfg = cfg or ForecastConfig()
    features_path = Path(features_path)
    raw_df = pd.read_parquet(features_path)
    raw_df = normalize_and_dedupe_candles(raw_df)

    n_trading_days = int(raw_df['session_date_ist'].nunique())
    last_ts_utc = str(raw_df['timestamp_utc'].max().isoformat())
    n_symbols = int(raw_df['symbol'].nunique())
    feat_cols = _select_feature_columns(raw_df)
    mom_col = 'ret_5' if 'ret_5' in raw_df.columns else (feat_cols[0] if feat_cols else None)

    # Latest row per symbol for live/practice forecast table
    latest_rows = (
        raw_df.sort_values(['symbol', 'timestamp_utc'])
        .groupby('symbol', as_index=False)
        .tail(1)
        .reset_index(drop=True)
    )
    X_latest = latest_rows[feat_cols].to_numpy(dtype=float)

    horizon_reports: dict[str, Any] = {}
    health_reports: dict[str, Any] = {}
    per_symbol_forecasts: dict[str, dict[str, Any]] = {
        str(sym): {} for sym in latest_rows['symbol'].tolist()
    }
    now_iso = datetime.now(timezone.utc).isoformat()

    for horizon in HORIZON_LABELS:
        bars = HORIZON_BARS[horizon]
        thresh = cfg.neutral_threshold_for(horizon)
        labeled = build_session_aware_horizon_targets(raw_df, horizon=horizon, neutral_threshold=thresh)
        valid_df = labeled[labeled['target_status'] == 'VALID'].copy().reset_index(drop=True)

        splits = purged_chronological_splits(valid_df, n_splits=1, purge_bars=bars)
        if not splits:
            horizon_reports[horizon] = {'status': 'INSUFFICIENT_DATA', 'valid_rows': int(len(valid_df))}
            continue

        tr_idx, va_idx, te_idx = splits[0]
        X_all = valid_df[feat_cols].to_numpy(dtype=float)
        y_ret = valid_df['future_return'].to_numpy(dtype=float)
        y_cls = valid_df['direction_idx'].to_numpy(dtype=int)
        mom_all = valid_df[mom_col].to_numpy(dtype=float) if mom_col else np.zeros(len(valid_df))

        X_tr, X_va, X_te = X_all[tr_idx], X_all[va_idx], X_all[te_idx]
        y_ret_tr, y_ret_va, y_ret_te = y_ret[tr_idx], y_ret[va_idx], y_ret[te_idx]
        y_cls_tr, y_cls_va, y_cls_te = y_cls[tr_idx], y_cls[va_idx], y_cls[te_idx]

        # 1. Baselines on val (for unbiased model selection) and test split (for reporting)
        train_mom_std = float(np.nanstd(mom_all[tr_idx]))
        baselines_va = _baseline_predictions(y_ret_tr, y_cls_tr, mom_all[va_idx], len(va_idx), mom_std=train_mom_std)
        baselines_te = _baseline_predictions(y_ret_tr, y_cls_tr, mom_all[te_idx], len(te_idx), mom_std=train_mom_std)
        results: dict[str, Any] = {}
        for bname, (bp, br) in baselines_te.items():
            # Simple symmetric baseline residual band from train split std
            b_std = float(np.std(y_ret_tr - np.mean(y_ret_tr)))
            results[bname] = {
                'direction': evaluate_direction_metrics(y_cls_te, bp),
                'regression': evaluate_regression_and_intervals(
                    y_ret_te, br, br - 1.28 * b_std, br + 1.28 * b_std
                ),
                'calibrated': False,
                'temperature': 1.0,
            }

        # 2. ML candidates — fit on train, select on validation log_loss, calibrate & report on test
        best_model_name = 'baseline_historical_mean'
        best_val_log_loss = evaluate_direction_metrics(
            y_cls_va, baselines_va['baseline_historical_mean'][0]
        )['log_loss']
        fitted_pack: dict[str, Any] = {}

        for mname, (clf, reg) in _build_ml_candidates().items():
            clf.fit(X_tr, y_cls_tr)
            reg.fit(X_tr, y_ret_tr)

            final_clf = clf[-1] if isinstance(clf, Pipeline) else clf
            va_probs_raw = _align_probs(final_clf, clf.predict_proba(X_va))
            te_probs_raw = _align_probs(final_clf, clf.predict_proba(X_te))
            va_dir_metrics = evaluate_direction_metrics(y_cls_va, va_probs_raw)
            te_probs_cal, temp = calibrate_probabilities_chronological(va_probs_raw, y_cls_va, te_probs_raw)

            va_ret_pred = reg.predict(X_va)
            te_ret_pred = reg.predict(X_te)
            va_resid = y_ret_va - va_ret_pred
            q10_r = float(np.quantile(va_resid, cfg.interval_alpha))
            q90_r = float(np.quantile(va_resid, 1.0 - cfg.interval_alpha))

            dir_metrics = evaluate_direction_metrics(y_cls_te, te_probs_cal)
            reg_metrics = evaluate_regression_and_intervals(
                y_ret_te, te_ret_pred, te_ret_pred + q10_r, te_ret_pred + q90_r
            )
            results[mname] = {
                'direction': dir_metrics,
                'val_log_loss': va_dir_metrics['log_loss'],
                'regression': reg_metrics,
                'calibrated': True,
                'temperature': temp,
                'q10_resid': round(q10_r, 6),
                'q90_resid': round(q90_r, 6),
            }
            fitted_pack[mname] = (clf, reg, final_clf, temp, q10_r, q90_r)

            if va_dir_metrics['log_loss'] < best_val_log_loss:
                best_val_log_loss = va_dir_metrics['log_loss']
                best_model_name = mname

        # Choose best model for generating latest forecasts (fallback: historical mean if ML lost)
        if best_model_name in fitted_pack:
            b_clf, b_reg, b_final, b_temp, q10_r, q90_r = fitted_pack[best_model_name]
            lat_probs_raw = _align_probs(b_final, b_clf.predict_proba(X_latest))
            from quant.models.calibration import TemperatureCalibrator
            lat_probs = TemperatureCalibrator(temperature=b_temp).transform(lat_probs_raw)
            lat_ret = b_reg.predict(X_latest)
            is_cal = True
        else:
            counts = np.bincount(y_cls_tr, minlength=3).astype(float) + 1.0
            freq = counts / counts.sum()
            lat_probs = np.tile(freq, (len(latest_rows), 1))
            lat_ret = np.full(len(latest_rows), float(np.mean(y_ret_tr)))
            b_std = float(np.std(y_ret_tr - np.mean(y_ret_tr)))
            q10_r, q90_r = -1.28 * b_std, 1.28 * b_std
            is_cal = False

        base_ll = results['baseline_historical_mean']['direction']['log_loss']
        best_ll = results[best_model_name]['direction']['log_loss']
        best_cov = results[best_model_name]['regression']['interval_coverage_80pct']
        health = evaluate_model_health(
            horizon=horizon,
            model_id=f'phase14_{horizon.lower()}_{best_model_name}',
            trading_days=n_trading_days,
            last_data_timestamp_utc=last_ts_utc,
            out_of_sample_log_loss=best_ll,
            baseline_log_loss=base_ll,
            interval_coverage=best_cov,
            stale_after_minutes=cfg.stale_after_minutes,
            min_days_for_promotion=cfg.min_trading_days_for_promotion,
        )
        health_reports[horizon] = health

        for i, row in latest_rows.iterrows():
            sym = str(row['symbol'])
            cur_px = float(row['close'])
            pred_r = float(lat_ret[i])
            p_dn, p_nt, p_up = float(lat_probs[i, 0]), float(lat_probs[i, 1]), float(lat_probs[i, 2])
            dir_idx = int(np.argmax(lat_probs[i]))
            rec = format_prediction_record(
                symbol=sym,
                prediction_timestamp=now_iso,
                data_timestamp=str(row['timestamp_utc'].isoformat()),
                horizon=horizon,
                current_price=cur_px,
                predicted_price=cur_px * (1.0 + pred_r),
                expected_change_percent=pred_r * 100.0,
                direction=IDX_TO_DIRECTION[dir_idx],
                probability_up=p_up,
                probability_down=p_dn,
                probability_neutral=p_nt,
                prediction_interval_lower=cur_px * (1.0 + pred_r + q10_r),
                prediction_interval_upper=cur_px * (1.0 + pred_r + q90_r),
                model_id=f'phase14_{horizon.lower()}_{best_model_name}',
                model_version=cfg.model_version,
                data_quality='DELAYED_5M_YAHOO',
                calibrated=is_cal,
                status='PRACTICE_ONLY',
                reliability_label=health['status'],
            )
            per_symbol_forecasts[sym][horizon] = rec

        horizon_reports[horizon] = {
            'horizon_bars': bars,
            'neutral_threshold_pct': round(thresh * 100.0, 4),
            'valid_rows': int(len(valid_df)),
            'train_rows': int(len(tr_idx)),
            'val_rows': int(len(va_idx)),
            'test_rows': int(len(te_idx)),
            'purge_bars': bars,
            'selected_model': best_model_name,
            'selected_beats_baseline': best_ll < base_ll,
            'models': results,
        }

    elapsed = round(time.perf_counter() - t0, 2)
    payload: dict[str, Any] = {
        'phase': 14,
        'model_version': cfg.model_version,
        'dataset_version': cfg.dataset_version,
        'generated_at_utc': now_iso,
        'last_data_timestamp_utc': last_ts_utc,
        'trading_days': n_trading_days,
        'symbols_count': n_symbols,
        'feature_count': len(feat_cols),
        'train_elapsed_sec': elapsed,
        'config': cfg.to_dict(),
        'production_ready': False,
        'promotion_gate_note': (
            f'Requires >= {cfg.min_trading_days_for_promotion} trading days & sustained out-of-sample '
            f'improvement over baselines. Current dataset has {n_trading_days} days (PRACTICE_ONLY).'
        ),
        'horizons': horizon_reports,
        'health': health_reports,
        'forecasts': per_symbol_forecasts,
    }

    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(payload, indent=2), encoding='utf-8')

    if snapshot_path:
        snap_file = Path(snapshot_path)
        snap_file.parent.mkdir(parents=True, exist_ok=True)
        snap_file.write_text(json.dumps(payload, separators=(',', ':')), encoding='utf-8')

    return payload


if __name__ == '__main__':
    report = run_multi_horizon_training()
    print(f"Phase 14 completed in {report['train_elapsed_sec']}s | days={report['trading_days']} | symbols={report['symbols_count']}")
    for h, info in report['horizons'].items():
        sel = info.get('selected_model')
        ll = info['models'][sel]['direction']['log_loss'] if sel else None
        bll = info['models']['baseline_historical_mean']['direction']['log_loss'] if sel else None
        cov = info['models'][sel]['regression']['interval_coverage_80pct'] if sel else None
        print(f"  {h}: best={sel} log_loss={ll} (baseline={bll}) beats={info.get('selected_beats_baseline')} cov80={cov}")
