"""
Centralized Position Monitoring, Trailing Stop & Dynamic Exit Engine (Phase 20).

Guarantees:
- Stop-loss NEVER widens against the position.
- Partial profit milestones are idempotent (never booked twice).
- `ADD_QUANTITY` always requires explicit Risk + Allocation approval.
- Stale market data blocks automated actions conservatively.
- Maintains an immutable audit log of every decision.
"""
from __future__ import annotations

import math
import threading
import uuid
from datetime import datetime, timezone
from typing import Any

from app.services.platform_config import platform_config
from quant.position_mgmt.config import PositionMgmtConfig

DECISIONS: tuple[str, ...] = (
    'HOLD',
    'REDUCE',
    'MOVE_STOP',
    'ACTIVATE_TRAILING_STOP',
    'PARTIAL_EXIT',
    'FULL_EXIT',
    'ADD_QUANTITY',
)


def _round_tick(price: float, tick: float = 0.05) -> float:
    return round(round(price / tick) * tick, 2)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class PositionManagementEngine:
    def __init__(self, cfg: PositionMgmtConfig | None = None) -> None:
        self._lock = threading.Lock()
        self.cfg = cfg or PositionMgmtConfig()
        self._audit_log: list[dict[str, Any]] = []
        self._booked_milestones: set[str] = set()
        self._kill_switch_active = False

    def set_kill_switch(self, active: bool) -> dict[str, Any]:
        with self._lock:
            self._kill_switch_active = bool(active)
            return {'kill_switch_active': self._kill_switch_active, 'blind_liquidation': False}

    def get_audit_log(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            return list(reversed(self._audit_log[-limit:]))

    def evaluate_position(
        self,
        *,
        position_id: str,
        symbol: str,
        side: str,
        entry_price: float,
        current_price: float,
        remaining_qty: int,
        initial_stop_loss: float,
        current_stop_loss: float,
        target_price: float,
        highest_price: float | None = None,
        lowest_price: float | None = None,
        holding_minutes: int = 0,
        data_age_minutes: float = 0.0,
        thesis_reversed: bool = False,
        ai_confidence_drop: float = 0.0,
        regime_label: str = 'NORMAL',
        add_qty_approved: bool = False,
        risk_veto: bool = False,
        near_market_close: bool = False,
    ) -> dict[str, Any]:
        with self._lock:
            tick = platform_config.get().stop_loss_tick_size
            side_u = side.upper()
            is_long = side_u in ('BUY', 'LONG')
            if not math.isfinite(entry_price) or entry_price <= 0:
                rec: dict[str, Any] = {
                    'decision_id': f'pm-{uuid.uuid4().hex[:10]}',
                    'position_id': position_id,
                    'symbol': symbol.upper(),
                    'side': side_u,
                    'decision': 'HOLD',
                    'reason': f'Invalid entry_price ({entry_price}); must be finite and > 0',
                    'supporting_indicators': ['invalid_entry_price'],
                    'entry_price': entry_price,
                    'current_price': round(current_price, 2) if math.isfinite(current_price) else current_price,
                    'remaining_qty': int(remaining_qty),
                    'unrealized_pnl_inr': 0.0,
                    'move_pct': 0.0,
                    'mfe_pct': 0.0,
                    'mae_pct': 0.0,
                    'initial_stop_loss': round(initial_stop_loss, 2),
                    'current_stop_loss': round(current_stop_loss, 2),
                    'proposed_stop_loss': round(current_stop_loss, 2),
                    'proposed_qty': 0,
                    'target_price': round(target_price, 2),
                    'risk_validation': 'VETOED' if risk_veto else 'PASS',
                    'execution_mode': 'PAPER_SHADOW',
                    'timestamp_utc': _now(),
                }
                self._audit_log.append(rec)
                return rec
            hi = max(float(highest_price or current_price), current_price, entry_price)
            lo = min(float(lowest_price or current_price), current_price, entry_price)

            move_pct = ((current_price - entry_price) / entry_price * 100.0) if is_long else ((entry_price - current_price) / entry_price * 100.0)
            mfe_pct = ((hi - entry_price) / entry_price * 100.0) if is_long else ((entry_price - lo) / entry_price * 100.0)
            mae_pct = ((lo - entry_price) / entry_price * 100.0) if is_long else ((entry_price - hi) / entry_price * 100.0)
            unrealized_pnl = round(((current_price - entry_price) if is_long else (entry_price - current_price)) * remaining_qty, 2)

            def _emit(decision: str, reason: str, proposed_sl: float | None = None, proposed_qty: int = 0, supporting: list[str] | None = None) -> dict[str, Any]:
                # Never allow stop-loss widening!
                final_sl = current_stop_loss
                if proposed_sl is not None:
                    cand = _round_tick(proposed_sl, tick)
                    if is_long and cand > current_stop_loss:
                        final_sl = cand
                    elif (not is_long) and cand < current_stop_loss:
                        final_sl = cand

                rec: dict[str, Any] = {
                    'decision_id': f'pm-{uuid.uuid4().hex[:10]}',
                    'position_id': position_id,
                    'symbol': symbol.upper(),
                    'side': side_u,
                    'decision': decision,
                    'reason': reason,
                    'supporting_indicators': list(supporting or []),
                    'entry_price': round(entry_price, 2),
                    'current_price': round(current_price, 2),
                    'remaining_qty': int(remaining_qty),
                    'unrealized_pnl_inr': unrealized_pnl,
                    'move_pct': round(move_pct, 3),
                    'mfe_pct': round(mfe_pct, 3),
                    'mae_pct': round(mae_pct, 3),
                    'initial_stop_loss': round(initial_stop_loss, 2),
                    'current_stop_loss': round(current_stop_loss, 2),
                    'proposed_stop_loss': round(final_sl, 2),
                    'proposed_qty': int(proposed_qty),
                    'target_price': round(target_price, 2),
                    'risk_validation': 'VETOED' if risk_veto else 'PASS',
                    'execution_mode': 'PAPER_SHADOW',
                    'timestamp_utc': _now(),
                }
                self._audit_log.append(rec)
                return rec

            # Safety guards first
            if self._kill_switch_active:
                return _emit('HOLD', 'Kill switch active — automated changes paused (no blind liquidation)', supporting=['kill_switch'])
            if risk_veto:
                return _emit('HOLD', 'Risk Engine vetoed automated modification', supporting=['risk_veto'])
            if data_age_minutes > self.cfg.stale_after_minutes:
                return _emit('HOLD', f'Market data stale ({data_age_minutes:.0f}m > {self.cfg.stale_after_minutes}m) — holding safely', supporting=['stale_data'])

            # Hard stop-loss or target hit
            sl_hit = (current_price <= current_stop_loss) if is_long else (current_price >= current_stop_loss)
            tp_hit = (current_price >= target_price) if is_long else (current_price <= target_price)
            if sl_hit:
                return _emit('FULL_EXIT', 'Stop-loss level reached', proposed_qty=remaining_qty, supporting=['stop_loss_hit'])
            if tp_hit:
                return _emit('FULL_EXIT', 'Target price reached', proposed_qty=remaining_qty, supporting=['target_hit'])
            if near_market_close:
                return _emit('FULL_EXIT', 'Approaching NSE intraday session close', proposed_qty=remaining_qty, supporting=['session_close'])

            # Thesis reversal or severe AI deterioration
            if thesis_reversed:
                return _emit('FULL_EXIT', 'Original trading thesis reversed by market structure', proposed_qty=remaining_qty, supporting=['thesis_reversed'])
            if ai_confidence_drop >= self.cfg.ai_exit_warning_drop and move_pct < 0 and remaining_qty > 0:
                return _emit('REDUCE', f'AI confidence deteriorated ({ai_confidence_drop:.2f}) while in drawdown', proposed_qty=max(1, remaining_qty // 2), supporting=['ai_deterioration'])

            # Partial profit booking (idempotent per position milestone)
            milestone_key = f'{position_id}:M1'
            if move_pct >= self.cfg.partial_exit_milestone_pct and milestone_key not in self._booked_milestones and remaining_qty >= 2:
                self._booked_milestones.add(milestone_key)
                exit_qty = max(1, math.floor(remaining_qty * self.cfg.partial_exit_fraction))
                be_sl = entry_price * (1.0 + self.cfg.breakeven_cost_buffer_pct / 100.0) if is_long else entry_price * (1.0 - self.cfg.breakeven_cost_buffer_pct / 100.0)
                return _emit('PARTIAL_EXIT', f'Profit milestone +{self.cfg.partial_exit_milestone_pct:.1f}% reached; book {exit_qty} & protect remainder', proposed_sl=be_sl, proposed_qty=exit_qty, supporting=['partial_profit_milestone'])

            # Percentage-based trailing stop-loss
            if move_pct >= self.cfg.trailing_stop_activation_pct:
                trail_sl = hi * (1.0 - self.cfg.trailing_stop_distance_pct / 100.0) if is_long else lo * (1.0 + self.cfg.trailing_stop_distance_pct / 100.0)
                improves = (trail_sl > current_stop_loss + tick) if is_long else (trail_sl < current_stop_loss - tick)
                if improves:
                    return _emit('ACTIVATE_TRAILING_STOP', f'Trailing stop ({self.cfg.trailing_stop_distance_pct:.1f}% from peak) locks in gains', proposed_sl=trail_sl, supporting=['trailing_stop_pct'])

            # Breakeven stop movement (+1.5% + cost buffer)
            if move_pct >= self.cfg.breakeven_activation_pct:
                be_sl = entry_price * (1.0 + self.cfg.breakeven_cost_buffer_pct / 100.0) if is_long else entry_price * (1.0 - self.cfg.breakeven_cost_buffer_pct / 100.0)
                improves = (be_sl > current_stop_loss + tick) if is_long else (be_sl < current_stop_loss - tick)
                if improves:
                    return _emit('MOVE_STOP', f'Moved stop to breakeven (+{self.cfg.breakeven_cost_buffer_pct:.2f}% cost buffer)', proposed_sl=be_sl, supporting=['breakeven_protection'])

            # Time-based exit when momentum stalled
            if holding_minutes >= self.cfg.max_holding_minutes and abs(move_pct) < 0.30:
                return _emit('FULL_EXIT', f'Holding limit ({holding_minutes}m) reached with stalled move', proposed_qty=remaining_qty, supporting=['time_stop'])

            # Optional scale-in ONLY when explicitly approved by Risk + Allocation engines and regime aligns with side
            expected_add_regime = 'STRONG_BULLISH' if is_long else 'STRONG_BEARISH'
            if add_qty_approved and move_pct > 0.8 and regime_label.upper() == expected_add_regime:
                return _emit('ADD_QUANTITY', 'Scale-in approved by Risk & Allocation engines', proposed_qty=1, supporting=['risk_allocation_approved'])

            return _emit('HOLD', 'Position tracking normally within stop/target parameters', supporting=['normal_hold'])


position_mgmt_engine = PositionManagementEngine()
