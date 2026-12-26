"""
Phase 5 Intelligence Pipeline & Honest Comparative Backtest (Phase 4 vs Phase 5).
Runs offline/locally using all candidate models stored inside Phase 4 bundles.
Saves summary JSON to `data/models/intelligence_evaluation_{dataset_version}.json`
and publishes lightweight results to Neon PostgreSQL for Vercel dashboard display.
"""
import json
import os
import time
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import joblib
import numpy as np
import pandas as pd

from quant.intelligence.config import IntelligenceConfig
from quant.intelligence.disagreement import compute_disagreement
from quant.intelligence.drift_monitor import ModelDriftMonitor, compute_psi
from quant.intelligence.ensemble import (
    build_ensemble_snapshot,
    compute_validation_weights,
)
from quant.intelligence.model_selector import AdaptiveModelSelector
from quant.intelligence.no_trade import AdvancedNoTradeEngine
from quant.intelligence.opportunity_ranker import OpportunityRanker
from quant.intelligence.quality_scorer import compute_quality_score
from quant.intelligence.regime_detector import MarketRegimeDetector
from quant.models.config import HORIZONS, IDX_TO_CLASS, IntradayCostConfig
from quant.models.dataset import encode_design_matrix, load_research_dataset
from quant.models.validation import (
    evaluate_direction,
    evaluate_quantiles,
    evaluate_trading_expectancy,
    purged_chronological_splits,
)


def run_intelligence_evaluation(
    features_path: str = 'data/datasets/nifty50_v1/features.parquet',
    labels_path: str = 'data/datasets/nifty50_v1/labels.parquet',
    dataset_version: str = 'nifty50_v1',
    artifact_root: str = 'data/models',
) -> dict[str, Any]:
    t0 = time.monotonic()
    cfg = IntelligenceConfig()
    cost_cfg = IntradayCostConfig()
    rt_cost = cost_cfg.round_trip_cost_pct()
    regime_det = MarketRegimeDetector()
    selector = AdaptiveModelSelector(cfg)
    no_trade_eng = AdvancedNoTradeEngine(cfg)
    ranker = OpportunityRanker(cost_cfg)
    drift_mon = ModelDriftMonitor(min_samples=cfg.min_drift_samples)

    feat_all = pd.read_parquet(features_path)
    feat_all['timestamp_utc'] = pd.to_datetime(feat_all['timestamp_utc'], utc=True)
    trading_days = int(feat_all['timestamp_utc'].dt.tz_convert('Asia/Kolkata').dt.date.nunique())
    latest_snap = feat_all.sort_values('timestamp_utc').groupby('symbol').tail(1).reset_index(drop=True)
    latest_regime = regime_det.detect_from_snapshot(latest_snap)
    latest_ts_utc = latest_snap['timestamp_utc'].max().isoformat()

    report: dict[str, Any] = {
        'dataset_version': dataset_version,
        'generated_at_utc': datetime.now(timezone.utc).isoformat(),
        'trading_days': trading_days,
        'latest_timestamp_utc': latest_ts_utc,
        'latest_regime': latest_regime,
        'round_trip_cost_pct': round(rt_cost * 100.0, 4),
        'horizons': {},
    }

    for h in ('1h', '2h', '3h'):
        bundle_path = os.path.join(artifact_root, f'bundle_{h}_{dataset_version}.joblib')
        if not os.path.exists(bundle_path):
            report['horizons'][h] = {'error': f'Missing bundle: {bundle_path}'}
            continue
        bundle = joblib.load(bundle_path)
        all_dir = bundle.get('all_direction_models')
        all_reg = bundle.get('all_quantile_models')
        if not all_dir or not all_reg:
            report['horizons'][h] = {'error': 'Bundle missing all_direction_models/all_quantile_models; re-run train.py'}
            continue

        df = load_research_dataset(features_path, labels_path, horizon=h)
        splits = purged_chronological_splits(df, n_splits=1, purge_bars=HORIZONS[h])
        if not splits:
            report['horizons'][h] = {'error': 'Insufficient timestamps for purged split'}
            continue
        tr_idx, va_idx, te_idx = splits[0]
        train_df, val_df, test_df = df.iloc[tr_idx], df.iloc[va_idx], df.iloc[te_idx]

        num_cols, cat_cols = bundle['num_cols'], bundle['cat_cols']
        cats, meds = bundle['cat_categories'], bundle['medians']
        X_va, _, _ = encode_design_matrix(val_df, num_cols, cat_cols, cats, meds)
        X_te, _, _ = encode_design_matrix(test_df, num_cols, cat_cols, cats, meds)
        X_lat, _, _ = encode_design_matrix(latest_snap, num_cols, cat_cols, cats, meds)

        y_va_c, y_te_c = val_df['y_class'].to_numpy(), test_df['y_class'].to_numpy()
        y_te_r = test_df['future_return'].to_numpy()

        # Collect calibrated validation & test probabilities for every member
        va_probs, te_probs, lat_probs = {}, {}, {}
        val_ll: dict[str, float] = {}
        for name, (m, cal) in all_dir.items():
            p_va = cal.transform(m.predict_proba(X_va))
            p_te = cal.transform(m.predict_proba(X_te))
            p_lt = cal.transform(m.predict_proba(X_lat))
            va_probs[name] = p_va
            te_probs[name] = p_te
            lat_probs[name] = p_lt
            val_ll[name] = evaluate_direction(y_va_c, p_va)['log_loss']

        te_quants, lat_quants = {}, {}
        for name, rm in all_reg.items():
            te_quants[name] = rm.predict_quantiles(X_te)
            lat_quants[name] = rm.predict_quantiles(X_lat)

        # Best single Phase 4 model (chosen by validation log-loss ONLY)
        best_single = bundle['direction_model_name']
        single_dir_m = evaluate_direction(y_te_c, te_probs[best_single])
        single_dir_ex = evaluate_trading_expectancy(y_te_r, te_probs[best_single], prob_threshold=0.55)
        single_q_m = evaluate_quantiles(y_te_r, te_quants[bundle['quantile_model_name']])

        # Simple average ensemble (excludes majority dummy baseline)
        simple_ens = build_ensemble_snapshot(te_probs, te_quants, val_ll, method='simple_average')
        simple_m = evaluate_direction(y_te_c, simple_ens['probabilities'])
        simple_ex = evaluate_trading_expectancy(y_te_r, simple_ens['probabilities'], prob_threshold=0.55)
        simple_qm = evaluate_quantiles(y_te_r, simple_ens['quantiles'])

        # Validation-weighted ensemble (never sees test/future labels)
        weighted_ens = build_ensemble_snapshot(te_probs, te_quants, val_ll, smoothing=cfg.weight_smoothing, method='val_logloss_weighted')
        weighted_m = evaluate_direction(y_te_c, weighted_ens['probabilities'])
        weighted_ex = evaluate_trading_expectancy(y_te_r, weighted_ens['probabilities'], prob_threshold=0.55)
        weighted_qm = evaluate_quantiles(y_te_r, weighted_ens['quantiles'])

        # Regime selector decision (honest fallback when sample count < min_regime_samples)
        selection = selector.select(
            horizon=h,
            regime=latest_regime['regime'],
            global_val_losses=val_ll,
            regime_sample_counts={latest_regime['regime']: len(val_df) if trading_days >= 20 else 0},
        )

        # Drift check (first 6 numeric features PSI between train & test)
        psi_map = {}
        for col in num_cols[:8]:
            if col in train_df.columns and col in test_df.columns:
                psi_map[col] = round(compute_psi(train_df[col].to_numpy(), test_df[col].to_numpy()), 4)
        health = drift_mon.assess_health(
            sample_count=len(test_df) if trading_days >= 20 else trading_days,
            feature_psi_map=psi_map,
            recent_log_loss=weighted_m['log_loss'],
            baseline_log_loss=val_ll.get(best_single),
            recent_coverage=weighted_qm['q10_q90_coverage'],
        )

        # Latest 50-stock ensemble predictions + disagreement + quality + advanced NO-TRADE + cost ranking
        lat_ens = build_ensemble_snapshot(lat_probs, lat_quants, val_ll, smoothing=cfg.weight_smoothing, method='val_logloss_weighted')
        dis = compute_disagreement(
            {k: v for k, v in lat_probs.items() if k != 'baseline_majority'},
            {k: v['q50'] for k, v in lat_quants.items()},
        )

        stock_records = []
        for i in range(len(latest_snap)):
            row = latest_snap.iloc[i]
            p_vec = lat_ens['probabilities'][i]
            p_dn, p_ne, p_up = float(p_vec[0]), float(p_vec[1]), float(p_vec[2])
            pred_dir = IDX_TO_CLASS[int(np.argmax(p_vec))]
            q10, q50, q90 = float(lat_ens['quantiles']['q10'][i]), float(lat_ens['quantiles']['q50'][i]), float(lat_ens['quantiles']['q90'][i])
            width = max(0.0, q90 - q10)
            net_est = abs(q50) - rt_cost
            agree = float(dis['agreement_score'][i])

            q_info = compute_quality_score(
                prob_up=p_up, prob_down=p_dn, prob_neutral=p_ne,
                agreement_score=agree, interval_width_pct=width,
                expected_net_return_pct=net_est,
                data_quality_status='VALID',
                trading_days_history=trading_days,
                health_status=health['status'],
                regime=latest_regime['regime'],
            )
            nt_info = no_trade_eng.evaluate(
                prob_down=p_dn, prob_neutral=p_ne, prob_up=p_up,
                q10_return=q10, q50_return=q50, q90_return=q90,
                round_trip_cost_pct=rt_cost,
                agreement_score=agree,
                quality_score=q_info['quality_score'],
                data_quality_status='VALID',
                health_status=health['status'],
                trading_days_history=trading_days,
                regime=latest_regime['regime'],
            )
            stock_records.append({
                'symbol': str(row['symbol']),
                'sector': str(row.get('sector', 'Other')),
                'timestamp_utc': row['timestamp_utc'].isoformat(),
                'reference_price': round(float(row['close']), 4),
                'horizon': h,
                'regime': latest_regime['regime'],
                'predicted_direction': pred_dir,
                'prob_down': round(p_dn, 4),
                'prob_neutral': round(p_ne, 4),
                'prob_up': round(p_up, 4),
                'q10_return': round(q10, 6),
                'q50_return': round(q50, 6),
                'q90_return': round(q90, 6),
                'agreement_score': agree,
                'disagreement_level': dis['level'][i],
                'quality_score': q_info['quality_score'],
                'quality_band': q_info['quality_band'],
                'quality_components': q_info['components'],
                'quality_reasons': {'positive': q_info['positive_factors'], 'negative': q_info['negative_factors']},
                'decision_status': nt_info['decision_status'],
                'reason_codes': nt_info['reason_codes'],
                'primary_reason': nt_info['primary_reason'],
                'flags': nt_info['flags'],
            })

        ranked = ranker.rank(stock_records)

        report['horizons'][h] = {
            'status': 'VALIDATION',
            'weights': weighted_ens['weights'],
            'selection': selection,
            'health': health,
            'psi_map': psi_map,
            'comparison': {
                'phase4_best_single': {'model': best_single, 'direction': single_dir_m, 'expectancy': single_dir_ex, 'quantiles': single_q_m},
                'simple_ensemble': {'direction': simple_m, 'expectancy': simple_ex, 'quantiles': simple_qm},
                'val_weighted_ensemble': {'direction': weighted_m, 'expectancy': weighted_ex, 'quantiles': weighted_qm},
            },
            'counts': {
                'bullish': len(ranked['bullish_candidates']),
                'bearish': len(ranked['bearish_candidates']),
                'no_trade': len(ranked['no_trade']),
            },
            'rankings': ranked['all_ranked'],
        }

    report['total_duration_s'] = round(time.monotonic() - t0, 2)
    out_path = os.path.join(artifact_root, f'intelligence_evaluation_{dataset_version}.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2)
    report['report_path'] = out_path
    return report


def publish_intelligence_to_db(report: dict[str, Any]) -> dict[str, Any]:
    """Persist Phase 5 intelligence snapshot idempotently to Neon PostgreSQL."""
    from dotenv import load_dotenv
    load_dotenv(override=False)

    from app import create_app, db
    from app.models.intelligence_models import (
        EnsembleEvaluationResultRow,
        EnsembleRegistryRow,
        EnsembleWeightRow,
        MarketRegimeHistoryRow,
        ModelHealthEventRow,
        ModelHealthHistoryRow,
        OpportunityRankingRow,
        PredictionQualityHistoryRow,
    )

    dataset_version = report['dataset_version']
    reg = report['latest_regime']
    ts_utc = pd.to_datetime(report['latest_timestamp_utc'], utc=True).to_pydatetime()

    app = create_app()
    saved_rankings = 0
    with app.app_context():
        # Regime record (idempotent)
        existing_reg = MarketRegimeHistoryRow.query.filter_by(timestamp_utc=ts_utc, version=reg['version']).first()
        if existing_reg is None:
            db.session.add(MarketRegimeHistoryRow(
                timestamp_utc=ts_utc,
                regime=reg['regime'],
                confidence=float(reg['confidence']),
                reason=reg.get('reason'),
                features_json=reg.get('features'),
                version=reg['version'],
            ))

        for h, info in report.get('horizons', {}).items():
            if 'error' in info:
                continue
            ens_id = f'phase5-ens-{h}-{dataset_version}'
            erow = db.session.get(EnsembleRegistryRow, ens_id)
            if erow is None:
                erow = EnsembleRegistryRow(ensemble_id=ens_id)
                db.session.add(erow)
            erow.horizon = h
            erow.method = 'val_logloss_weighted'
            erow.dataset_version = dataset_version
            erow.members_json = list(info['weights'].keys())
            erow.status = 'VALIDATION'
            db.session.flush()

            # Weights
            for m_name, w in info['weights'].items():
                wrow = EnsembleWeightRow.query.filter_by(ensemble_id=ens_id, regime='GLOBAL', model_name=m_name).first()
                if wrow is None:
                    db.session.add(EnsembleWeightRow(ensemble_id=ens_id, regime='GLOBAL', model_name=m_name, weight=float(w)))
                else:
                    wrow.weight = float(w)

            # Comparison metrics
            EnsembleEvaluationResultRow.query.filter_by(horizon=h, dataset_version=dataset_version).delete()
            for strat_name, metrics in info['comparison'].items():
                db.session.add(EnsembleEvaluationResultRow(
                    horizon=h,
                    dataset_version=dataset_version,
                    strategy_name=strat_name,
                    metrics_json=metrics,
                ))

            # Health snapshot
            hl = info['health']
            db.session.add(ModelHealthHistoryRow(
                horizon=h,
                status=hl['status'],
                max_psi=float(hl['max_psi']),
                sample_count=int(report['trading_days']),
                details_json={'psi_map': info.get('psi_map'), 'reasons': hl.get('reasons')},
            ))
            if hl['status'] in ('WARNING', 'DEGRADED', 'SUSPENDED'):
                db.session.add(ModelHealthEventRow(
                    horizon=h,
                    severity=hl['status'],
                    event_type='DRIFT_OR_DEGRADATION',
                    message='; '.join(hl.get('reasons') or ['Health alert']),
                ))

            # Opportunity rankings + quality history (idempotent)
            for item in info['rankings']:
                item_ts = pd.to_datetime(item['timestamp_utc'], utc=True).to_pydatetime()
                op = OpportunityRankingRow.query.filter_by(symbol=item['symbol'], horizon=h, timestamp_utc=item_ts).first()
                if op is None:
                    op = OpportunityRankingRow(symbol=item['symbol'], horizon=h, timestamp_utc=item_ts)
                    db.session.add(op)
                op.rank = int(item['rank'])
                op.sector = item['sector']
                op.reference_price = Decimal(str(round(float(item['reference_price']), 4)))
                op.regime = item['regime']
                op.predicted_direction = item['predicted_direction']
                op.prob_down = float(item['prob_down'])
                op.prob_neutral = float(item['prob_neutral'])
                op.prob_up = float(item['prob_up'])
                op.q10_return = float(item['q10_return'])
                op.q50_return = float(item['q50_return'])
                op.q90_return = float(item['q90_return'])
                op.estimated_cost_pct = float(item['estimated_cost_pct'])
                op.net_return_est_pct = float(item['net_return_est_pct'])
                op.quality_score = float(item['quality_score'])
                op.agreement_score = float(item['agreement_score'])
                op.disagreement_level = item['disagreement_level']
                op.ranking_score = float(item['ranking_score'])
                op.decision_status = item['decision_status']
                op.reason_codes_json = item['reason_codes']

                qh = PredictionQualityHistoryRow.query.filter_by(symbol=item['symbol'], horizon=h, timestamp_utc=item_ts).first()
                if qh is None:
                    qh = PredictionQualityHistoryRow(symbol=item['symbol'], horizon=h, timestamp_utc=item_ts)
                    db.session.add(qh)
                qh.quality_score = float(item['quality_score'])
                qh.quality_band = item['quality_band']
                qh.agreement_score = float(item['agreement_score'])
                qh.disagreement_level = item['disagreement_level']
                qh.components_json = item['quality_components']
                qh.reasons_json = item['quality_reasons']
                saved_rankings += 1

        db.session.commit()
    return {'rankings_saved': saved_rankings, 'regime': reg['regime']}


if __name__ == '__main__':
    rep = run_intelligence_evaluation()
    pub = publish_intelligence_to_db(rep)
    print(json.dumps({'duration_s': rep['total_duration_s'], 'regime': rep['latest_regime']['regime'], 'published': pub}, indent=2))
