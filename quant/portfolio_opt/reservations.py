"""Thread-safe Capital Reservation Ledger (Phase 19)."""
from __future__ import annotations

import math
import threading
import uuid
from datetime import datetime, timezone
from typing import Any


class CapitalReservationLedger:
    """Prevents concurrent workers from allocating the same capital twice."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._reservations: dict[str, dict[str, Any]] = {}

    def total_reserved_inr(self) -> float:
        with self._lock:
            return round(
                sum(r['amount_inr'] for r in self._reservations.values() if r['status'] == 'ACTIVE'),
                2,
            )

    def reserve(
        self,
        *,
        proposal_id: str,
        symbol: str,
        amount_inr: float,
        available_capital_inr: float,
    ) -> dict[str, Any]:
        with self._lock:
            if proposal_id in self._reservations:
                return {**self._reservations[proposal_id], 'duplicate_blocked': True}
            active_sum = sum(r['amount_inr'] for r in self._reservations.values() if r['status'] == 'ACTIVE')
            if (
                not math.isfinite(float(amount_inr))
                or not math.isfinite(float(available_capital_inr))
                or amount_inr <= 0
                or (active_sum + amount_inr) > available_capital_inr
            ):
                return {
                    'status': 'REJECTED',
                    'proposal_id': proposal_id,
                    'reason': f'Insufficient or invalid unreserved capital (requested ₹{amount_inr}, free ₹{max(0.0, available_capital_inr - active_sum):.2f})',
                }
            rec = {
                'reservation_id': f'res-{uuid.uuid4().hex[:10]}',
                'proposal_id': proposal_id,
                'symbol': symbol.upper(),
                'amount_inr': round(float(amount_inr), 2),
                'status': 'ACTIVE',
                'created_at_utc': datetime.now(timezone.utc).isoformat(),
                'duplicate_blocked': False,
            }
            self._reservations[proposal_id] = rec
            return rec

    def release(self, proposal_id: str) -> dict[str, Any]:
        with self._lock:
            rec = self._reservations.get(proposal_id)
            if not rec:
                return {'status': 'NOT_FOUND', 'proposal_id': proposal_id}
            rec['status'] = 'RELEASED'
            rec['released_at_utc'] = datetime.now(timezone.utc).isoformat()
            return rec

    def list_all(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(reversed(list(self._reservations.values())))


reservation_ledger = CapitalReservationLedger()
