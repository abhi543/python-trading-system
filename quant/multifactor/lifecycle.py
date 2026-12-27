"""
7-State Signal Lifecycle Manager (Phase 9).
Prevents invalid state jumps and distinguishes provisional from confirmed signals.
"""
LIFECYCLE_STATES: tuple[str, ...] = (
    'DETECTED',
    'AWAITING_CONFIRMATION',
    'CONFIRMED',
    'ACTIVE_RESEARCH_SIGNAL',
    'INVALIDATED',
    'EXPIRED',
    'CLOSED',
)

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    'DETECTED': {'AWAITING_CONFIRMATION', 'INVALIDATED', 'EXPIRED'},
    'AWAITING_CONFIRMATION': {'CONFIRMED', 'INVALIDATED', 'EXPIRED'},
    'CONFIRMED': {'ACTIVE_RESEARCH_SIGNAL', 'INVALIDATED', 'EXPIRED'},
    'ACTIVE_RESEARCH_SIGNAL': {'CLOSED', 'INVALIDATED', 'EXPIRED'},
    'INVALIDATED': set(),
    'EXPIRED': set(),
    'CLOSED': set(),
}


def transition_signal_state(current: str, target: str) -> dict[str, object]:
    cur = current.upper()
    tgt = target.upper()
    if cur not in ALLOWED_TRANSITIONS:
        raise ValueError(f'Unknown current state: {current}')
    if tgt not in ALLOWED_TRANSITIONS[cur]:
        raise ValueError(f'Invalid lifecycle transition: {cur} -> {tgt}')
    return {'previous': cur, 'current': tgt, 'is_terminal': len(ALLOWED_TRANSITIONS[tgt]) == 0}
