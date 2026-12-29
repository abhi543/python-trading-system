"""
Purged chronological walk-forward validation and comprehensive evaluation metrics.
Zero random train/test splitting — synchronized timestamp boundaries across all 50 stocks.
"""
import logging

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    log_loss,
    mean_absolute_error,
    precision_score,
    recall_score,
    root_mean_squared_error,
)

from quant.models.config import IntradayCostConfig


logger = logging.getLogger(__name__)


def purged_chronological_splits(
    df: pd.DataFrame,
    n_splits: int = 3,
    purge_bars: int = 36,
    train_frac: float = 0.50,
    val_frac: float = 0.25,
) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """
    Create synchronized chronological (train, val, test) index tuples across all stocks.
    Applies a strict `purge_bars` timestamp gap between train->val and val->test so
    overlapping future labels (up to 3h = 36 bars) NEVER leak across boundaries.
    """
    uniq_ts = sorted(df['timestamp_utc'].unique())
    n_ts = len(uniq_ts)
    if n_ts >= (purge_bars * 2 + 40):
        step = max(1, (n_ts - int(n_ts * (train_frac + val_frac))) // max(n_splits, 1))
        splits = []
        for k in range(n_splits):
            t_end = int(n_ts * train_frac) + k * step
            v_start = t_end + purge_bars
            v_end = v_start + max(15, int(n_ts * 0.15))
            te_start = v_end + purge_bars
            te_end = te_start + max(15, int(n_ts * 0.15))
            if te_end > n_ts:
                break
            tr_idx = df.index[df['timestamp_utc'].isin(uniq_ts[:t_end])].to_numpy()
            va_idx = df.index[df['timestamp_utc'].isin(uniq_ts[v_start:v_end])].to_numpy()
            te_idx = df.index[df['timestamp_utc'].isin(uniq_ts[te_start:te_end])].to_numpy()
            if len(tr_idx) and len(va_idx) and len(te_idx):
                splits.append((tr_idx, va_idx, te_idx))
        if splits:
            return splits

    # Single chronological split with strict purge gap (handles compact 5-day 2h/3h datasets)
    if n_ts >= (purge_bars * 2 + 30):
        rem = n_ts - (purge_bars * 2)
        t_end = max(10, int(rem * 0.55))
        v_start = t_end + purge_bars
        v_end = v_start + max(10, int(rem * 0.225))
        te_start = v_end + purge_bars
    else:
        gap = max(1, min(purge_bars, n_ts // 12))
        logger.warning(
            'Compact dataset (%d timestamps < %d): reducing purge gap from %d to %d bars',
            n_ts, purge_bars * 2 + 30, purge_bars, gap,
        )
        t_end = int(n_ts * 0.55)
        v_start = t_end + gap
        v_end = int(n_ts * 0.78)
        te_start = v_end + gap
        if v_start >= v_end or te_start >= n_ts:
            return []
    tr_idx = df.index[df['timestamp_utc'].isin(uniq_ts[:t_end])].to_numpy()
    va_idx = df.index[df['timestamp_utc'].isin(uniq_ts[v_start:v_end])].to_numpy()
    te_idx = df.index[df['timestamp_utc'].isin(uniq_ts[te_start:])].to_numpy()
    return [(tr_idx, va_idx, te_idx)] if (len(tr_idx) and len(va_idx) and len(te_idx)) else []


def expected_calibration_error(y_true: np.ndarray, probs: np.ndarray, n_bins: int = 10) -> float:
    conf = probs.max(axis=1)
    pred = probs.argmax(axis=1)
    correct = (pred == y_true).astype(float)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for b0, b1 in zip(bins[:-1], bins[1:]):
        mask = (conf >= b0) & (conf < b1 if b1 < 1.0 else conf <= b1)
        if np.any(mask):
            ece += (np.sum(mask) / n) * abs(float(correct[mask].mean()) - float(conf[mask].mean()))
    return round(float(ece), 5)


def multiclass_brier_score(y_true: np.ndarray, probs: np.ndarray) -> float:
    one_hot = np.eye(3)[y_true.astype(int)]
    return round(float(np.mean(np.sum((probs - one_hot) ** 2, axis=1))), 5)


def evaluate_direction(y_true: np.ndarray, probs: np.ndarray) -> dict:
    preds = probs.argmax(axis=1)
    clipped = np.clip(probs, 1e-12, 1.0)
    return {
        'accuracy': round(float(accuracy_score(y_true, preds)), 4),
        'precision_macro': round(float(precision_score(y_true, preds, average='macro', zero_division=0)), 4),
        'recall_macro': round(float(recall_score(y_true, preds, average='macro', zero_division=0)), 4),
        'f1_macro': round(float(f1_score(y_true, preds, average='macro', zero_division=0)), 4),
        'log_loss': round(float(log_loss(y_true, clipped, labels=[0, 1, 2])), 5),
        'brier_score': multiclass_brier_score(y_true, clipped),
        'ece': expected_calibration_error(y_true, clipped),
        'per_class_precision': {
            'DOWN': round(float(precision_score(y_true == 0, preds == 0, zero_division=0)), 4),
            'NEUTRAL': round(float(precision_score(y_true == 1, preds == 1, zero_division=0)), 4),
            'UP': round(float(precision_score(y_true == 2, preds == 2, zero_division=0)), 4),
        },
        'confusion_matrix': confusion_matrix(y_true, preds, labels=[0, 1, 2]).tolist(),
    }


def _pinball(y: np.ndarray, y_hat: np.ndarray, q: float) -> float:
    diff = y - y_hat
    return float(np.mean(np.maximum(q * diff, (q - 1.0) * diff)))


def evaluate_quantiles(y_true: np.ndarray, q_preds: dict[str, np.ndarray]) -> dict:
    q10, q50, q90 = q_preds['q10'], q_preds['q50'], q_preds['q90']
    coverage = float(np.mean((y_true >= q10) & (y_true <= q90)))
    width = float(np.mean(q90 - q10))
    dir_acc = float(np.mean((q50 >= 0) == (y_true >= 0)))
    return {
        'mae': round(float(mean_absolute_error(y_true, q50)), 6),
        'rmse': round(float(root_mean_squared_error(y_true, q50)), 6),
        'median_abs_err': round(float(np.median(np.abs(y_true - q50))), 6),
        'directional_accuracy': round(dir_acc, 4),
        'pinball_q10': round(_pinball(y_true, q10, 0.10), 6),
        'pinball_q50': round(_pinball(y_true, q50, 0.50), 6),
        'pinball_q90': round(_pinball(y_true, q90, 0.90), 6),
        'q10_q90_coverage': round(coverage, 4),
        'avg_interval_width': round(width, 6),
    }


def evaluate_trading_expectancy(
    y_ret: np.ndarray,
    probs: np.ndarray,
    prob_threshold: float = 0.55,
    cost_config: IntradayCostConfig | None = None,
) -> dict:
    """Hypothetical net-of-cost expectancy using realistic NSE intraday cost assumptions."""
    cc = cost_config or IntradayCostConfig()
    rt_cost = cc.round_trip_cost_pct()
    p_down, p_up = probs[:, 0], probs[:, 2]
    sides = np.where((p_up >= prob_threshold) & (p_up > p_down), 1.0,
                     np.where((p_down >= prob_threshold) & (p_down > p_up), -1.0, 0.0))
    eligible = sides != 0.0
    n_sig = int(np.sum(eligible))
    if n_sig == 0:
        return {
            'eligible_signals': 0, 'round_trip_cost_pct': round(rt_cost * 100.0, 4),
            'gross_expectancy_pct': 0.0, 'net_expectancy_pct': 0.0, 'win_rate': 0.0, 'profit_factor': 0.0,
        }
    gross = sides[eligible] * y_ret[eligible]
    net = gross - rt_cost
    wins = net[net > 0]
    losses = net[net < 0]
    if len(losses) and losses.sum() != 0:
        pf = float(wins.sum() / abs(losses.sum()))
    elif len(wins):
        pf = 99.99
    else:
        pf = 0.0
    return {
        'eligible_signals': n_sig,
        'round_trip_cost_pct': round(rt_cost * 100.0, 4),
        'gross_expectancy_pct': round(float(gross.mean()) * 100.0, 4),
        'net_expectancy_pct': round(float(net.mean()) * 100.0, 4),
        'win_rate': round(float(np.mean(net > 0)), 4),
        'avg_win_pct': round(float(wins.mean()) * 100.0, 4) if len(wins) else 0.0,
        'avg_loss_pct': round(float(losses.mean()) * 100.0, 4) if len(losses) else 0.0,
        'profit_factor': round(pf, 3),
    }
