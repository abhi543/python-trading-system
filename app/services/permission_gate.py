"""
Hybrid Execution Permission Gate & 13-State Order Lifecycle (Phase 13).
Enforces strict backend hierarchy:
  AI_ENGINE -> STRATEGY_ENGINE -> RISK_ENGINE -> EXECUTION_ENGINE <- HUMAN_OPERATOR
AI and Strategy modules can NEVER bypass Risk, submit live orders, or modify risk limits.
"""
from datetime import datetime, timezone
from typing import Any

ORDER_LIFECYCLE_STATES: tuple[str, ...] = (
    'CREATED', 'VALIDATING', 'REJECTED', 'APPROVED', 'SUBMITTED',
    'OPEN', 'PARTIALLY_FILLED', 'FILLED', 'CANCEL_PENDING',
    'CANCELLED', 'REJECTED_BY_BROKER', 'EXPIRED', 'ERROR',
)

VALID_ACTORS: tuple[str, ...] = (
    'AI_ENGINE', 'STRATEGY_ENGINE', 'RISK_ENGINE', 'EXECUTION_ENGINE', 'HUMAN_OPERATOR',
)

EMERGENCY_STEPS: tuple[str, ...] = (
    'STOP_NEW_PROPOSALS',
    'BLOCK_NEW_ORDER_SUBMISSIONS',
    'CANCEL_PENDING_ENTRY_ORDERS',
    'HOLD_OPEN_POSITIONS_FOR_POLICY_REVIEW',  # Never blindly liquidate on service failure
)


class HybridPermissionGate:
    def __init__(self) -> None:
        self._seen_idempotency_keys: set[str] = set()
        self._emergency_active: bool = False
        self._audit_log: list[dict[str, Any]] = []

    def _log(self, event: str, actor: str, detail: str) -> None:
        self._audit_log.append({
            'timestamp_utc': datetime.now(timezone.utc).isoformat(),
            'event': event,
            'actor': actor,
            'detail': detail,
        })

    def authorize_action(self, actor: str, action: str) -> bool:
        a = str(actor or '').strip().upper()
        act = str(action or '').strip().upper()
        if not a or not act:
            self._log('PERMISSION_DENIED', a or 'UNKNOWN', f'Blocked {act or "UNKNOWN"}')
            return False
        if act == 'PLACE_BROKER_ORDER':
            allowed = (a == 'EXECUTION_ENGINE')
        elif act == 'MODIFY_RISK_LIMITS':
            allowed = (a == 'HUMAN_OPERATOR')
        elif act == 'EMERGENCY_SHUTDOWN':
            allowed = (a == 'HUMAN_OPERATOR')
        elif act == 'PROPOSE_TRADE':
            allowed = (a in ('AI_ENGINE', 'STRATEGY_ENGINE'))
        elif act == 'APPROVE_RISK':
            allowed = (a == 'RISK_ENGINE')
        else:
            allowed = False
        if not allowed:
            self._log('PERMISSION_DENIED', a, f'Blocked {act}')
        return allowed

    def validate_execution_request(
        self,
        actor: str,
        idempotency_key: str,
        strategy_approved: bool,
        risk_approved: bool,
        risk_engine_available: bool = True,
        live_mode_requested: bool = False,
        live_trading_enabled: bool = False,
    ) -> dict[str, Any]:
        """Backend-enforced pre-submission gate. Fails CLOSED on missing risk engine or duplicate key."""
        if self._emergency_active:
            return {'allowed': False, 'order_state': 'REJECTED', 'reason': 'EMERGENCY_SHUTDOWN_ACTIVE'}
        if not self.authorize_action(actor, 'PLACE_BROKER_ORDER'):
            return {'allowed': False, 'order_state': 'REJECTED', 'reason': f'{actor} cannot submit orders directly'}
        if not risk_engine_available:
            return {'allowed': False, 'order_state': 'REJECTED', 'reason': 'RISK_ENGINE_UNAVAILABLE (fail-closed)'}
        if not strategy_approved:
            return {'allowed': False, 'order_state': 'REJECTED', 'reason': 'STRATEGY_APPROVAL_REQUIRED'}
        if not risk_approved:
            return {'allowed': False, 'order_state': 'REJECTED', 'reason': 'RISK_APPROVAL_REQUIRED (cannot bypass)'}
        if live_mode_requested and not live_trading_enabled:
            return {'allowed': False, 'order_state': 'REJECTED', 'reason': 'LIVE_TRADING_DISABLED'}
        clean_key = str(idempotency_key).strip() if idempotency_key is not None else ''
        if not clean_key:
            return {'allowed': False, 'order_state': 'REJECTED', 'reason': 'IDEMPOTENCY_KEY_REQUIRED'}
        if clean_key in self._seen_idempotency_keys:
            return {'allowed': False, 'order_state': 'REJECTED', 'reason': 'DUPLICATE_ORDER_IDEMPOTENCY_KEY'}

        self._seen_idempotency_keys.add(clean_key)
        self._log('ORDER_APPROVED_FOR_SUBMISSION', str(actor or '').strip().upper(), f'key={clean_key}')
        return {'allowed': True, 'order_state': 'APPROVED', 'reason': 'Passed hybrid permission gate'}

    def trigger_emergency_shutdown(self, actor: str, reason: str = 'Manual operator shutdown') -> dict[str, Any]:
        if not self.authorize_action(actor, 'EMERGENCY_SHUTDOWN'):
            raise PermissionError('Only HUMAN_OPERATOR can trigger emergency shutdown')
        self._emergency_active = True
        self._log('EMERGENCY_SHUTDOWN', actor, reason)
        return {
            'emergency_active': True,
            'steps_executed': list(EMERGENCY_STEPS),
            'reason': reason,
            'blind_liquidation': False,
        }

    def clear_emergency_shutdown(self, actor: str) -> None:
        if not self.authorize_action(actor, 'EMERGENCY_SHUTDOWN'):
            raise PermissionError('Only HUMAN_OPERATOR can clear emergency shutdown')
        self._emergency_active = False
        self._log('EMERGENCY_CLEARED', actor, 'Cleared by operator')

    def get_audit_log(self) -> list[dict[str, Any]]:
        return list(self._audit_log)


permission_gate = HybridPermissionGate()
