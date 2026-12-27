"""
Correlation & Redundancy Control (Phase 16).

Prevents artificial confidence inflation caused by counting correlated signals
(e.g., TECHNICAL + AI_FORECAST + MARKET_REGIME all derived from OHLCV price trends)
as fully independent votes.
"""
from __future__ import annotations

from typing import Any
import numpy as np

# Evidence groups (sources within the same group share underlying variance)
SOURCE_GROUPS: dict[str, str] = {
    'AI_FORECAST': 'PRICE_MODEL',
    'TECHNICAL': 'PRICE_MODEL',
    'MARKET_REGIME': 'PRICE_CONTEXT',
    'VOLUME': 'FLOW',
    'SECTOR': 'CROSS_SECTION',
    'MARKET_BREADTH': 'CROSS_SECTION',
}

# Configurable baseline weights (NOT claimed to be statistically optimal yet)
BASE_WEIGHTS: dict[str, float] = {
    'AI_FORECAST': 0.25,
    'TECHNICAL': 0.18,
    'MARKET_REGIME': 0.20,
    'VOLUME': 0.12,
    'SECTOR': 0.12,
    'MARKET_BREADTH': 0.13,
}

# Group caps prevent one correlated family from dominating consensus
GROUP_MAX_WEIGHT: dict[str, float] = {
    'PRICE_MODEL': 0.36,    # AI + Technical share underlying OHLCV
    'PRICE_CONTEXT': 0.22,
    'FLOW': 0.15,
    'CROSS_SECTION': 0.27,  # Sector + Breadth
}


def compute_group_adjusted_weights(
    available_sources: list[str],
    base_weights: dict[str, float] | None = None,
) -> dict[str, float]:
    """
    Re-weight available sources while capping each correlated group's total share.
    Missing/UNAVAILABLE sources receive 0.0 weight.
    """
    bw = base_weights or BASE_WEIGHTS
    raw = {s: float(bw.get(s, 0.10)) for s in available_sources}
    if not raw:
        return {}

    # Cap per group
    group_totals: dict[str, float] = {}
    for s, w in raw.items():
        g = SOURCE_GROUPS.get(s, 'OTHER')
        group_totals[g] = group_totals.get(g, 0.0) + w

    adjusted = dict(raw)
    for g, g_tot in group_totals.items():
        cap = GROUP_MAX_WEIGHT.get(g, 0.35)
        if g_tot > cap:
            scale = cap / g_tot
            for s in adjusted:
                if SOURCE_GROUPS.get(s, 'OTHER') == g:
                    adjusted[s] *= scale

    total = sum(adjusted.values())
    if total <= 0:
        return {s: 0.0 for s in raw}
    return {s: round(w / total, 4) for s, w in adjusted.items()}


def compute_pairwise_correlation(signal_matrix: dict[str, list[float]]) -> dict[str, dict[str, float]]:
    """Compute Pearson correlation across sources' signed directions (-1, 0, +1)."""
    keys = sorted(signal_matrix.keys())
    out: dict[str, dict[str, float]] = {k: {} for k in keys}
    for k1 in keys:
        a = np.array(signal_matrix[k1], dtype=float)
        for k2 in keys:
            b = np.array(signal_matrix[k2], dtype=float)
            if len(a) < 3 or np.std(a) == 0 or np.std(b) == 0:
                out[k1][k2] = 1.0 if k1 == k2 else 0.0
            else:
                out[k1][k2] = round(float(np.corrcoef(a, b)[0, 1]), 3)
    return out
