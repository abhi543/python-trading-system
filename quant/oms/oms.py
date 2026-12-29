"""
Centralized 14-State Order Management System (Phase 18).

Safety rules:
- Every order requires a valid `risk_authorization_token`.
- Idempotent by `idempotency_key` (never duplicates orders).
- Uncertain broker timeouts transition to `UNKNOWN` -> `RECONCILIATION_REQUIRED` (NO blind retries).
- Emergency stop halts new submissions without blind liquidation.
- Live broker execution is locked OFF (`PAPER_SHADOW` only).
"""
from __future__ import annotations

import math
import threading
import uuid
from datetime import datetime, timezone
from typing import Any

ORDER_STATES: tuple[str, ...] = (
    'CREATED',
    'VALIDATING',
    'RISK_AUTHORIZED',
    'SUBMISSION_PENDING',
    'SUBMITTED',
    'OPEN',
    'PARTIALLY_FILLED',
    'FILLED',
    'CANCEL_PENDING',
    'CANCELLED',
    'REJECTED',
    'EXPIRED',
    'UNKNOWN',
    'RECONCILIATION_REQUIRED',
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class CentralizedOMS:
    def __init__(self, execution_mode: str = 'PAPER_SHADOW') -> None:
        self._lock = threading.Lock()
        self._execution_mode = execution_mode.upper()
        self._new_entries_halted = False
        self._orders: dict[str, dict[str, Any]] = {}
        self._by_idempotency: dict[str, str] = {}

    def halt_new_entries(self, halted: bool = True) -> dict[str, Any]:
        with self._lock:
            self._new_entries_halted = bool(halted)
            return {'new_entries_halted': self._new_entries_halted, 'blind_liquidation': False}

    def _transition(self, order: dict[str, Any], new_state: str, note: str = '') -> None:
        assert new_state in ORDER_STATES, f'Invalid state {new_state}'
        order['state'] = new_state
        order['updated_at_utc'] = _now()
        order['history'].append({'state': new_state, 'timestamp_utc': order['updated_at_utc'], 'note': note})

    def create_and_submit(
        self,
        *,
        idempotency_key: str,
        symbol: str,
        side: str,
        qty: int,
        reference_price: float,
        order_type: str = 'LIMIT',
        risk_authorization_token: str | None = None,
        risk_approved_qty: int = 0,
        data_stale: bool = False,
        simulate_timeout: bool = False,
        account_mode: str = 'PAPER',
    ) -> dict[str, Any]:
        with self._lock:
            if idempotency_key in self._by_idempotency:
                existing = self._orders[self._by_idempotency[idempotency_key]]
                return {**existing, 'duplicate_blocked': True}

            oid = f'oms-{uuid.uuid4().hex[:12]}'
            order: dict[str, Any] = {
                'internal_order_id': oid,
                'broker_order_id': None,
                'idempotency_key': idempotency_key,
                'account_mode': account_mode.upper(),
                'execution_mode': self._execution_mode,
                'symbol': symbol.upper(),
                'side': side.upper(),
                'order_type': order_type.upper(),
                'requested_qty': int(qty),
                'filled_qty': 0,
                'remaining_qty': int(qty),
                'avg_fill_price': None,
                'reference_price': round(float(reference_price), 4),
                'fills': [],
                'risk_authorization_token': risk_authorization_token,
                'state': 'CREATED',
                'created_at_utc': _now(),
                'updated_at_utc': _now(),
                'history': [{'state': 'CREATED', 'timestamp_utc': _now(), 'note': 'Order created'}],
                'duplicate_blocked': False,
            }
            self._orders[oid] = order
            self._by_idempotency[idempotency_key] = oid

            self._transition(order, 'VALIDATING', 'Checking emergency halt, risk auth, qty cap & data freshness')
            if self._new_entries_halted:
                self._transition(order, 'REJECTED', 'Emergency halt active — new entries stopped')
                return order
            if not risk_authorization_token:
                self._transition(order, 'REJECTED', 'Missing valid risk_authorization_token')
                return order
            if qty <= 0 or qty > risk_approved_qty:
                self._transition(order, 'REJECTED', f'Requested qty {qty} exceeds risk-approved qty {risk_approved_qty}')
                return order
            if data_stale:
                self._transition(order, 'REJECTED', 'Market data stale — submission aborted')
                return order
            if account_mode.upper() == 'LIVE':
                self._transition(order, 'REJECTED', 'Live broker execution disabled (Zerodha NOT_CONNECTED)')
                return order

            self._transition(order, 'RISK_AUTHORIZED', f'Authorized via {risk_authorization_token}')
            self._transition(order, 'SUBMISSION_PENDING', 'Queued for paper/shadow execution')

            if simulate_timeout:
                self._transition(order, 'UNKNOWN', 'Simulated broker timeout — NO blind retry')
                self._transition(order, 'RECONCILIATION_REQUIRED', 'Check broker orderbook before any retry')
                return order

            order['broker_order_id'] = f'PAPER-{uuid.uuid4().hex[:8].upper()}'
            self._transition(order, 'SUBMITTED', 'Accepted into paper simulator')
            self._transition(order, 'OPEN', 'Awaiting fills')
            return order

    def record_fill(self, internal_order_id: str, *, fill_qty: int, fill_price: float) -> dict[str, Any]:
        with self._lock:
            order = self._orders.get(internal_order_id)
            if not order:
                return {'error': 'Order not found'}
            if order['state'] not in ('SUBMITTED', 'OPEN', 'PARTIALLY_FILLED'):
                return {'error': f'Cannot record fill for order in state {order["state"]}'}
            if not math.isfinite(float(fill_price)) or float(fill_price) <= 0:
                return {'error': f'Invalid fill_price {fill_price}; must be finite and > 0'}
            if fill_qty <= 0 or fill_qty > order['remaining_qty']:
                return {'error': f'Invalid fill_qty {fill_qty} for remaining {order["remaining_qty"]}'}
            total_val = sum(f['qty'] * f['price'] for f in order['fills']) + fill_qty * fill_price
            order['fills'].append({'qty': int(fill_qty), 'price': round(float(fill_price), 4), 'timestamp_utc': _now()})
            order['filled_qty'] += int(fill_qty)
            order['remaining_qty'] -= int(fill_qty)
            order['avg_fill_price'] = round(total_val / order['filled_qty'], 4)
            new_state = 'FILLED' if order['remaining_qty'] == 0 else 'PARTIALLY_FILLED'
            self._transition(order, new_state, f'Fill {fill_qty} @ {fill_price}')
            return order

    def cancel_order(self, internal_order_id: str, reason: str = 'Operator cancel') -> dict[str, Any]:
        with self._lock:
            order = self._orders.get(internal_order_id)
            if not order:
                return {'error': 'Order not found'}
            if order['state'] in ('FILLED', 'CANCELLED', 'REJECTED', 'EXPIRED', 'UNKNOWN', 'RECONCILIATION_REQUIRED'):
                return order
            self._transition(order, 'CANCEL_PENDING', reason)
            self._transition(order, 'CANCELLED', reason)
            return order

    def list_orders(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            if limit <= 0:
                return []
            return list(reversed(list(self._orders.values())[-limit:]))

    def get_health(self) -> dict[str, Any]:
        with self._lock:
            states: dict[str, int] = {}
            for o in self._orders.values():
                states[o['state']] = states.get(o['state'], 0) + 1
            return {
                'execution_mode': self._execution_mode,
                'live_execution_enabled': False,
                'zerodha_broker_status': 'NOT_CONNECTED',
                'new_entries_halted': self._new_entries_halted,
                'total_orders': len(self._orders),
                'state_counts': states,
                'reconciliation_required_count': states.get('RECONCILIATION_REQUIRED', 0),
            }


oms_engine = CentralizedOMS(execution_mode='PAPER_SHADOW')
