"""
Forecast Accountability Evaluator & NO-TRADE Audit (Phase 6).
Computes directional accuracy, precision/recall/F1, confusion matrix,
return forecast bias, MAE/RMSE, quantile coverage, calibration reliability bins,
and NO-TRADE avoided-loss vs. missed-opportunity stats with sample-size guards.
"""
from typing import Any
import numpy as np


def evaluate_accountability_records(rows: list[dict[str, Any]], min_samples: int = 30) -> dict[str, Any]:
    n = len(rows)
    if n == 0:
        return {'sample_count': 0, 'status': 'INSUFFICIENT_DATA', 'message': 'No completed outcomes yet'}

    y_true_ret = np.array([float(r['actual_return']) for r in rows], dtype=float)
    q50 = np.array([float(r.get('q50_return', 0.0)) for r in rows], dtype=float)
    q10 = np.array([float(r.get('q10_return', 0.0)) for r in rows], dtype=float)
    q90 = np.array([float(r.get('q90_return', 0.0)) for r in rows], dtype=float)
    pred_dir = [str(r['predicted_direction']) for r in rows]
    act_dir = [str(r['actual_direction']) for r in rows]

    errors = y_true_ret - q50
    correct = np.array([p == a for p, a in zip(pred_dir, act_dir)], dtype=float)
    in_band = ((y_true_ret >= q10) & (y_true_ret <= q90)).astype(float)

    per_class = {}
    for cls in ('UP', 'NEUTRAL', 'DOWN'):
        tp = sum(1 for p, a in zip(pred_dir, act_dir) if p == cls and a == cls)
        fp = sum(1 for p, a in zip(pred_dir, act_dir) if p == cls and a != cls)
        fn = sum(1 for p, a in zip(pred_dir, act_dir) if p != cls and a == cls)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        per_class[cls] = {'precision': round(prec, 4), 'recall': round(rec, 4), 'f1': round(f1, 4), 'support': tp + fn}

    return {
        'sample_count': n,
        'status': 'SUFFICIENT' if n >= min_samples else 'INSUFFICIENT_DATA',
        'directional_accuracy': round(float(correct.mean()), 4),
        'per_class': per_class,
        'mae': round(float(np.mean(np.abs(errors))), 6),
        'rmse': round(float(np.sqrt(np.mean(errors ** 2))), 6),
        'median_abs_error': round(float(np.median(np.abs(errors))), 6),
        'forecast_bias': round(float(np.mean(errors)), 6),
        'q10_q90_coverage': round(float(in_band.mean()), 4),
        'avg_interval_width': round(float(np.mean(q90 - q10)), 6),
    }


def evaluate_no_trade_decisions(rows: list[dict[str, Any]], big_move_pct: float = 0.005) -> dict[str, Any]:
    """Compare avoided losses vs. missed opportunities for NO_TRADE decisions."""
    nt_rows = [r for r in rows if r.get('decision_status') == 'NO_TRADE']
    if not nt_rows:
        return {'count': 0, 'status': 'INSUFFICIENT_DATA'}

    big_moves = sum(1 for r in nt_rows if abs(float(r['actual_return'])) >= big_move_pct)
    wrong_if_taken = sum(1 for r in nt_rows if r.get('predicted_direction') != r.get('actual_direction'))
    return {
        'count': len(nt_rows),
        'big_move_count': big_moves,
        'missed_big_move_rate': round(big_moves / len(nt_rows), 4),
        'avoided_wrong_dir_rate': round(wrong_if_taken / len(nt_rows), 4),
        'status': 'SUFFICIENT' if len(nt_rows) >= 30 else 'INSUFFICIENT_DATA',
    }


def reliability_diagram_bins(probs: np.ndarray, y_correct: np.ndarray, n_bins: int = 10) -> list[dict[str, Any]]:
    """Compute reliability diagram buckets (confidence vs observed accuracy)."""
    p = np.asarray(probs, dtype=float)
    y = np.asarray(y_correct, dtype=float)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    out = []
    for b0, b1 in zip(edges[:-1], edges[1:]):
        mask = (p >= b0) & (p < b1 if b1 < 1.0 else p <= b1)
        cnt = int(mask.sum())
        if cnt > 0:
            out.append({
                'bin_low': round(float(b0), 2),
                'bin_high': round(float(b1), 2),
                'count': cnt,
                'avg_confidence': round(float(p[mask].mean()), 4),
                'observed_freq': round(float(y[mask].mean()), 4),
            })
    return out
