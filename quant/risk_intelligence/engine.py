"""
Atomic Pre-Trade Risk Approval Engine & Permanent Audit Trail (Phase 17).

- Thread-safe `threading.Lock()` prevents concurrent approvals from oversubscribing risk.
- Defaults to `SHADOW_MODE` (`enforcement_mode='SHADOW'`).
- Never overwrites historical risk decisions.
"""
from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Any

from app.services.platform_config import platform_config
from quant.risk_intelligence.dynamic_risk import evaluate_dynamic_risk_adjustment
from quant.risk_intelligence.portfolio import compute_portfolio_risk_snapshot
from quant.risk_intelligence.sizing import evaluate_trade_sizing_and_stop


class AdvancedRiskEngine:
    def __init__(self, enforcement_mode: str = 'SHADOW') -> None:
        self._lock = threading.Lock()
        self._enforcement_mode = enforcement_mode.upper()
        self._audit_log: list[dict[str, Any]] = []
        self._reservations: dict[str, dict[str, Any]] = {}

    def get_mode(self) -> str:
        return self._enforcement_mode

    def get_audit_log(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            return list(reversed(self._audit_log[-limit:]))

    def evaluate_proposal(
        self,
        *,
        proposal_id: str | None = None,
        symbol: str,
        side: str,
        entry_price: float,
        stop_loss: float,
        target_price: float,
        requested_qty: int,
        positions: list[dict[str, Any]] | None = None,
        pending_orders: list[dict[str, Any]] | None = None,
        realized_pnl_today: float = 0.0,
        regime_label: str = 'UNCERTAIN',
        volatility_state: str = 'NORMAL_VOLATILITY',
        consecutive_losses: int = 0,
        data_stale: bool = False,
        broker_inconsistent: bool = False,
        consensus_conflicts: bool = False,
    ) -> dict[str, Any]:
        with self._lock:
            pid = proposal_id or f'risk-{uuid.uuid4().hex[:12]}'
            if pid in self._reservations:
                return {**self._reservations[pid], 'idempotent_replay': True}

            snap = compute_portfolio_risk_snapshot(
                positions=positions,
                pending_orders=pending_orders,
                realized_pnl_today=realized_pnl_today,
            )
            dyn = evaluate_dynamic_risk_adjustment(
                regime_label=regime_label,
                volatility_state=volatility_state,
                drawdown_pct=snap['drawdown_pct'],
                consecutive_losses=consecutive_losses,
                data_stale=data_stale,
                broker_inconsistent=broker_inconsistent,
                consensus_conflicts=consensus_conflicts,
            )
            # Subtract prior approved reservations so concurrent/distinct proposals on the same snapshot cannot oversubscribe risk
            reserved_cap = 0.0
            reserved_loss = 0.0
            reserved_count = 0
            for prev in self._reservations.values():
                if prev.get('approved_qty', 0) > 0:
                    sz = prev.get('sizing') or {}
                    reserved_cap += float(sz.get('estimated_capital_req_inr', 0.0) or 0.0)
                    reserved_loss += float(sz.get('estimated_loss_at_stop_inr', 0.0) or 0.0) + float(sz.get('estimated_costs_inr', 0.0) or 0.0)
                    reserved_count += 1

            eff_avail_cap = max(0.0, snap['available_capital_inr'] - reserved_cap)
            eff_daily_headroom = max(0.0, snap['daily_loss_headroom_inr'] - reserved_loss)
            eff_open_count = snap['open_positions_count'] + reserved_count

            sizing = evaluate_trade_sizing_and_stop(
                symbol=symbol,
                side=side,
                entry_price=entry_price,
                stop_loss=stop_loss,
                target_price=target_price,
                requested_qty=requested_qty,
                available_capital_inr=eff_avail_cap,
                remaining_daily_loss_inr=eff_daily_headroom,
                size_multiplier=dyn['size_multiplier'],
            )

            # Determine final outcome
            if dyn['action'] == 'MANUAL_REVIEW_REQUIRED':
                status = 'MANUAL_REVIEW_REQUIRED'
                approved_qty = 0
                reason = '; '.join(dyn['reasons'])
            elif dyn['action'] == 'TEMPORARILY_BLOCKED':
                status = 'TEMPORARILY_BLOCKED'
                approved_qty = 0
                reason = '; '.join(dyn['reasons'])
            elif eff_open_count >= snap['max_simultaneous_positions']:
                status = 'REJECTED'
                approved_qty = 0
                reason = f"Max simultaneous positions reached ({snap['max_simultaneous_positions']})"
            elif not sizing['valid']:
                status = 'REJECTED'
                approved_qty = 0
                reason = '; '.join(sizing['issues']) or 'Position sizing rejected trade'
            elif sizing['approved_qty'] < sizing['requested_qty']:
                status = 'APPROVED_WITH_REDUCED_SIZE'
                approved_qty = sizing['approved_qty']
                reason = f"Reduced {sizing['requested_qty']} -> {approved_qty} shares ({'; '.join(dyn['reasons'])})"
            else:
                status = 'APPROVED'
                approved_qty = sizing['approved_qty']
                reason = 'Passed all portfolio, stop-loss, R:R, and dynamic checks'

            token = f'auth-{uuid.uuid4().hex[:10]}' if approved_qty > 0 else None
            record: dict[str, Any] = {
                'proposal_id': pid,
                'authorization_token': token,
                'enforcement_mode': self._enforcement_mode,
                'config_version': platform_config.get().config_version,
                'timestamp_utc': datetime.now(timezone.utc).isoformat(),
                'symbol': symbol,
                'side': side.upper(),
                'status': status,
                'requested_qty': int(requested_qty),
                'approved_qty': int(approved_qty),
                'reason': reason,
                'dynamic_adjustment': dyn,
                'sizing': sizing,
                'portfolio_snapshot': snap,
                'can_bypass_hard_limits': False,
                'live_trading_enabled': False,
            }
            self._audit_log.append(record)
            self._reservations[pid] = record
            return record


advanced_risk_engine = AdvancedRiskEngine(enforcement_mode='SHADOW')
