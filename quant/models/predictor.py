"""Cached inference pipeline generating ModelPrediction records with NO-TRADE evaluation."""
import os
from typing import Optional

import joblib
import pandas as pd

from quant.models.config import IDX_TO_CLASS
from quant.models.dataset import encode_design_matrix
from quant.models.interfaces import ModelPrediction
from quant.models.no_trade import NoTradeEngine


class QuantPredictor:
    def __init__(self, artifact_root: str = 'data/models', no_trade_engine: Optional[NoTradeEngine] = None):
        self.artifact_root = artifact_root
        self.no_trade = no_trade_engine or NoTradeEngine()
        self._bundle_cache: dict[str, dict] = {}

    def load_bundle(self, horizon: str, dataset_version: str = 'nifty50_v1') -> Optional[dict]:
        key = f'{horizon}:{dataset_version}'
        if key in self._bundle_cache:
            return self._bundle_cache[key]
        path = os.path.join(self.artifact_root, f'bundle_{horizon}_{dataset_version}.joblib')
        if not os.path.exists(path):
            return None
        bundle = joblib.load(path)
        self._bundle_cache[key] = bundle
        return bundle

    def predict_batch(
        self,
        features_df: pd.DataFrame,
        horizons: tuple[str, ...] = ('1h', '2h', '3h'),
        dataset_version: str = 'nifty50_v1',
        data_quality_status: str = 'VALID',
    ) -> list[ModelPrediction]:
        if features_df is None or len(features_df) == 0:
            return []

        preds: list[ModelPrediction] = []
        for h in horizons:
            bundle = self.load_bundle(h, dataset_version)
            if bundle is None:
                for _, row in features_df.iterrows():
                    preds.append(ModelPrediction(
                        symbol=str(row['symbol']),
                        sector=str(row.get('sector', 'Other')),
                        timestamp_utc=str(row['timestamp_utc']),
                        reference_price=float(row['close']),
                        horizon=h,
                        prob_down=0.0, prob_neutral=1.0, prob_up=0.0,
                        predicted_direction='NEUTRAL', confidence=0.0,
                        q10_return=0.0, q50_return=0.0, q90_return=0.0,
                        q10_price=float(row['close']), q50_price=float(row['close']), q90_price=float(row['close']),
                        decision_status='MODEL_UNAVAILABLE',
                        no_trade_reason=f'No artifact for horizon {h}',
                        model_id='unavailable', model_version='none',
                        feature_version=str(row.get('feature_version', 'v1.0.0')),
                        data_quality_status=data_quality_status,
                    ))
                continue

            X, _, _ = encode_design_matrix(
                features_df,
                bundle['num_cols'],
                bundle['cat_cols'],
                bundle['cat_categories'],
                bundle['medians'],
            )
            raw_probs = bundle['direction_model'].predict_proba(X)
            probs = bundle['calibrator'].transform(raw_probs)
            qs = bundle['quantile_model'].predict_quantiles(X)

            for i in range(len(features_df)):
                row = features_df.iloc[i]
                ref_p = float(row['close'])
                p_d, p_n, p_u = float(probs[i, 0]), float(probs[i, 1]), float(probs[i, 2])
                pred_cls = IDX_TO_CLASS[int(probs[i].argmax())]
                conf = float(probs[i].max())
                q10, q50, q90 = float(qs['q10'][i]), float(qs['q50'][i]), float(qs['q90'][i])
                decision, reason = self.no_trade.evaluate(
                    p_d, p_n, p_u, q10, q50, q90, data_quality_status=data_quality_status, model_available=True
                )
                preds.append(ModelPrediction(
                    symbol=str(row['symbol']),
                    sector=str(row.get('sector', 'Other')),
                    timestamp_utc=str(row['timestamp_utc']),
                    reference_price=round(ref_p, 4),
                    horizon=h,
                    prob_down=round(p_d, 4),
                    prob_neutral=round(p_n, 4),
                    prob_up=round(p_u, 4),
                    predicted_direction=pred_cls,
                    confidence=round(conf, 4),
                    q10_return=round(q10, 6),
                    q50_return=round(q50, 6),
                    q90_return=round(q90, 6),
                    q10_price=round(ref_p * (1.0 + q10), 2),
                    q50_price=round(ref_p * (1.0 + q50), 2),
                    q90_price=round(ref_p * (1.0 + q90), 2),
                    decision_status=decision,
                    no_trade_reason=reason,
                    model_id=f"{bundle['direction_model_name']}_{h}",
                    model_version=bundle['model_version'],
                    feature_version=bundle['feature_version'],
                    data_quality_status=data_quality_status,
                ))
        return preds
