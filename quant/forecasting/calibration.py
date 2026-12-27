"""Calibration, reliability curves, and regression/interval evaluation for Phase 14."""
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    log_loss,
    mean_absolute_error,
    precision_score,
    recall_score,
    root_mean_squared_error,
)

from quant.models.calibration import TemperatureCalibrator
from quant.models.validation import expected_calibration_error, multiclass_brier_score


def compute_reliability_curve(y_true: np.ndarray, probs: np.ndarray, n_bins: int = 5) -> list[dict]:
    """Bin max predicted probability against empirical accuracy (reliability diagram data)."""
    conf = probs.max(axis=1)
    pred = probs.argmax(axis=1)
    correct = (pred == y_true).astype(float)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    curve = []
    for b0, b1 in zip(edges[:-1], edges[1:]):
        mask = (conf >= b0) & (conf < b1 if b1 < 1.0 else conf <= b1)
        count = int(np.sum(mask))
        curve.append({
            'bin_low': round(float(b0), 2),
            'bin_high': round(float(b1), 2),
            'count': count,
            'mean_confidence': round(float(conf[mask].mean()), 4) if count else None,
            'empirical_accuracy': round(float(correct[mask].mean()), 4) if count else None,
        })
    return curve


def evaluate_direction_metrics(y_true: np.ndarray, probs: np.ndarray) -> dict:
    """Comprehensive classification + calibration metrics for 3-class direction."""
    clipped = np.clip(probs, 1e-12, 1.0)
    clipped = clipped / clipped.sum(axis=1, keepdims=True)
    preds = clipped.argmax(axis=1)
    return {
        'accuracy': round(float(accuracy_score(y_true, preds)), 4),
        'balanced_accuracy': round(float(balanced_accuracy_score(y_true, preds)), 4),
        'precision_macro': round(float(precision_score(y_true, preds, average='macro', zero_division=0)), 4),
        'recall_macro': round(float(recall_score(y_true, preds, average='macro', zero_division=0)), 4),
        'f1_macro': round(float(f1_score(y_true, preds, average='macro', zero_division=0)), 4),
        'log_loss': round(float(log_loss(y_true, clipped, labels=[0, 1, 2])), 5),
        'brier_score': multiclass_brier_score(y_true, clipped),
        'ece': expected_calibration_error(y_true, clipped),
        'reliability_curve': compute_reliability_curve(y_true, clipped),
    }


def evaluate_regression_and_intervals(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    lower: np.ndarray,
    upper: np.ndarray,
) -> dict:
    """Evaluate return forecast error + Q10/Q90 interval coverage & width."""
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(root_mean_squared_error(y_true, y_pred))
    denom = np.maximum(np.abs(y_true), 1e-4)
    mape = float(np.mean(np.abs(y_true - y_pred) / denom)) * 100.0
    coverage = float(np.mean((y_true >= lower) & (y_true <= upper)))
    width = float(np.mean(upper - lower))
    dir_err = float(np.mean((y_pred >= 0.0) != (y_true >= 0.0)))
    return {
        'mae': round(mae, 6),
        'rmse': round(rmse, 6),
        'mape_pct': round(min(mape, 999.99), 2),
        'directional_error_rate': round(dir_err, 4),
        'interval_coverage_80pct': round(coverage, 4),
        'avg_interval_width_pct': round(width * 100.0, 4),
    }


def calibrate_probabilities_chronological(
    val_probs: np.ndarray,
    val_y: np.ndarray,
    test_probs: np.ndarray,
) -> tuple[np.ndarray, float]:
    """Fit temperature scaling strictly on validation split; transform test split."""
    cal = TemperatureCalibrator().fit(val_probs, val_y)
    return cal.transform(test_probs), round(cal.temperature, 4)
