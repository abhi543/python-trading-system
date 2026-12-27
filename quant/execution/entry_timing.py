"""
Intelligent Entry Timing Engine (Phase 11).
Decisions: ENTER_NOW, WAIT_FOR_BETTER_ENTRY, WAIT_FOR_CONFIRMATION, ENTRY_MISSED, CANCEL_TRADE.
Uses configurable expiry so entries are never delayed indefinitely.
"""
from typing import Any


def evaluate_entry_timing(
    current_price: float,
    proposed_entry: float,
    stop_loss: float,
    direction: str = 'LONG',
    max_chase_pct: float = 0.005,
    max_wait_minutes: int = 30,
    elapsed_minutes: int = 0,
    volume_confirmed: bool = True,
    data_quality_status: str = 'VALID',
) -> dict[str, Any]:
    if data_quality_status not in ('VALID', 'OK', 'DELAYED'):
        return {'decision': 'CANCEL_TRADE', 'reason': f'Data quality invalid ({data_quality_status})', 'expiry_minutes': 0}
    if current_price <= 0 or proposed_entry <= 0 or stop_loss <= 0:
        return {'decision': 'CANCEL_TRADE', 'reason': 'Invalid non-positive price input', 'expiry_minutes': 0}
    if elapsed_minutes >= max_wait_minutes:
        return {'decision': 'ENTRY_MISSED', 'reason': f'Expired after waiting {elapsed_minutes} min (limit {max_wait_minutes} min)', 'expiry_minutes': 0}

    is_long = direction.upper() in ('LONG', 'BUY', 'UP', 'UP_CANDIDATE')
    # Check if stop already breached
    if (is_long and current_price <= stop_loss) or (not is_long and current_price >= stop_loss):
        return {'decision': 'CANCEL_TRADE', 'reason': 'Price already breached stop-loss invalidation level', 'expiry_minutes': 0}

    drift_pct = ((current_price - proposed_entry) / proposed_entry) if is_long else ((proposed_entry - current_price) / proposed_entry)
    remaining = max(0, max_wait_minutes - elapsed_minutes)

    if drift_pct > max_chase_pct:
        return {'decision': 'WAIT_FOR_BETTER_ENTRY', 'reason': f'Price already ran {drift_pct*100:+.2f}% past proposed entry (> {max_chase_pct*100:.2f}% chase limit)', 'expiry_minutes': remaining}
    if not volume_confirmed:
        return {'decision': 'WAIT_FOR_CONFIRMATION', 'reason': 'Awaiting volume confirmation before entry', 'expiry_minutes': remaining}
    if drift_pct <= 0.0015:
        return {'decision': 'ENTER_NOW', 'reason': 'Price near or better than proposed entry with valid setup', 'expiry_minutes': remaining}

    return {'decision': 'WAIT_FOR_BETTER_ENTRY', 'reason': f'Slightly extended ({drift_pct*100:+.2f}%); consider pullback/limit', 'expiry_minutes': remaining}
