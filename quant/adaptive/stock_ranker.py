"""
Empirical-Bayes Shrinkage Adaptive Stock Ranker (Phase 8).
Ranks Nifty 50 stocks by reliability without letting small-sample lucky stocks
jump to #1. Advisory only — never deletes or excludes stocks automatically.
"""
from typing import Any


def rank_stocks_with_shrinkage(
    stock_stats: list[dict[str, Any]],
    prior_accuracy: float = 0.35,
    shrinkage_n: float = 50.0,
    min_reliable_n: int = 30,
) -> dict[str, Any]:
    """
    `stock_stats`: list of dicts with symbol, sample_count, accuracy, mae, avg_cost_pct.
    Shrunk accuracy = (n * acc + m * prior) / (n + m)
    """
    reliable: list[dict[str, Any]] = []
    insufficient: list[dict[str, Any]] = []

    for s in stock_stats:
        n = int(s.get('sample_count', 0))
        acc = float(s.get('accuracy', prior_accuracy))
        mae = float(s.get('mae', 0.005))
        shrunk_acc = (n * acc + shrinkage_n * prior_accuracy) / (n + shrinkage_n)
        # Advisory score combines shrunk accuracy & lower error penalty
        score = (shrunk_acc * 100.0) - min(mae * 2000.0, 20.0)
        entry = {
            'symbol': s['symbol'],
            'sample_count': n,
            'raw_accuracy': round(acc, 4),
            'shrunk_accuracy': round(shrunk_acc, 4),
            'mae': round(mae, 6),
            'advisory_score': round(score, 2),
            'evidence_status': 'SUFFICIENT' if n >= min_reliable_n else 'INSUFFICIENT_DATA',
        }
        if n >= min_reliable_n:
            reliable.append(entry)
        else:
            insufficient.append(entry)

    reliable.sort(key=lambda x: x['advisory_score'], reverse=True)
    insufficient.sort(key=lambda x: x['sample_count'], reverse=True)
    return {'ranked_reliable': reliable, 'insufficient_evidence': insufficient, 'advisory_only': True}
