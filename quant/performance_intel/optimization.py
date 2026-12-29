"""
Degradation Detection & Shadow Candidate Governance (Phase 21).

Hard safety guarantees:
- NEVER auto-promotes a candidate strategy.
- NEVER modifies live strategy configurations.
- Preserves full experiment history (including failed candidates).
"""
from __future__ import annotations

import math
import threading
import uuid
from datetime import datetime, timezone
from typing import Any


def detect_performance_degradation(
    metrics: dict[str, Any],
    *,
    min_trades: int = 20,
    min_win_rate_pct: float = 40.0,
    min_profit_factor: float = 1.0,
) -> dict[str, Any]:
    n = int(metrics.get('total_trades', 0) or 0)
    if n < min_trades:
        return {
            'status': 'INSUFFICIENT_DATA',
            'alerts': [],
            'note': f'Need >= {min_trades} closed trades before flagging degradation (have {n}).',
        }
    alerts: list[str] = []
    raw_wr = metrics.get('win_rate_pct')
    raw_pf = metrics.get('profit_factor')
    wr = float(raw_wr) if raw_wr is not None else 0.0
    pf = float(raw_pf) if raw_pf is not None else 0.0
    if not math.isfinite(wr) or wr < min_win_rate_pct:
        alerts.append(f'LOW_WIN_RATE: {wr}% < {min_win_rate_pct}%')
    if not math.isfinite(pf) or pf < min_profit_factor:
        alerts.append(f'LOW_PROFIT_FACTOR: {pf} < {min_profit_factor}')
    return {
        'status': 'DEGRADATION_ALERT' if alerts else 'HEALTHY',
        'alerts': alerts,
        'auto_disable_strategy': False,
    }


class ShadowCandidateRegistry:
    """Isolated registry for candidate strategy configs awaiting explicit human approval."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._candidates: list[dict[str, Any]] = []

    def register(
        self,
        *,
        name: str,
        params: dict[str, Any],
        rationale: str,
        oos_metrics: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            rec = {
                'candidate_id': f'cand-{uuid.uuid4().hex[:8]}',
                'name': name,
                'params': dict(params),
                'rationale': rationale,
                'oos_metrics': oos_metrics or {'status': 'PENDING_VALIDATION'},
                'approval_status': 'PENDING_HUMAN_APPROVAL',
                'auto_promoted': False,
                'created_at_utc': datetime.now(timezone.utc).isoformat(),
            }
            self._candidates.append(rec)
            return rec

    def list_all(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(reversed(self._candidates))


shadow_registry = ShadowCandidateRegistry()
