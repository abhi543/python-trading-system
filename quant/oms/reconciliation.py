"""Internal vs Broker Reconciliation Service (Phase 18)."""
from __future__ import annotations

from typing import Any


def reconcile_internal_vs_broker(
    internal_orders: list[dict[str, Any]],
    broker_orders: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    """Flag mismatches honestly; NEVER silently mutate history or auto-submit corrective orders."""
    if broker_orders is None:
        return {
            'status': 'BROKER_UNAVAILABLE',
            'discrepancies': [],
            'note': 'Zerodha broker book not connected — live reconciliation paused safely.',
            'auto_corrective_orders_submitted': False,
        }

    broker_by_id = {str(b.get('broker_order_id')): b for b in broker_orders if b.get('broker_order_id')}
    internal_by_bid = {str(o.get('broker_order_id')): o for o in internal_orders if o.get('broker_order_id')}
    discrepancies: list[dict[str, Any]] = []

    for io in internal_orders:
        if not io.get('broker_order_id') and io.get('state') in ('UNKNOWN', 'RECONCILIATION_REQUIRED'):
            discrepancies.append({
                'type': 'UNRECONCILED_INTERNAL_ORDER',
                'internal_order_id': io.get('internal_order_id'),
                'state': io.get('state'),
                'symbol': io.get('symbol'),
            })

    for bid, io in internal_by_bid.items():
        bo = broker_by_id.get(bid)
        if not bo:
            discrepancies.append({'type': 'MISSING_IN_BROKER', 'broker_order_id': bid, 'symbol': io.get('symbol')})
            continue
        if int(io.get('filled_qty', 0)) != int(bo.get('filled_qty', 0)):
            discrepancies.append({
                'type': 'QTY_MISMATCH',
                'broker_order_id': bid,
                'internal_filled': io.get('filled_qty'),
                'broker_filled': bo.get('filled_qty'),
            })
        if io.get('state') in ('OPEN', 'SUBMITTED') and bo.get('state') == 'CANCELLED':
            discrepancies.append({'type': 'CANCELLED_ACTIVE_MISMATCH', 'broker_order_id': bid})

    for bid, bo in broker_by_id.items():
        if bid not in internal_by_bid:
            discrepancies.append({'type': 'UNKNOWN_BROKER_ORDER', 'broker_order_id': bid, 'symbol': bo.get('symbol')})

    return {
        'status': 'DISCREPANCY_DETECTED' if discrepancies else 'MATCHED',
        'discrepancy_count': len(discrepancies),
        'discrepancies': discrepancies,
        'auto_corrective_orders_submitted': False,
    }
