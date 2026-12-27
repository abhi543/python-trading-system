"""
Unified Trading State Model & Honest Module Health Matrix (Phase 13).
Distinguishes STOPPED, INITIALIZING, READY, PAPER_TRADING, LIVE_TRADING, PAUSED, RISK_HALTED, ERROR.
Never reports fake ONLINE or READY states when a dependency is disconnected.
"""
from datetime import datetime, timezone
from typing import Any

TRADING_STATES: tuple[str, ...] = (
    'STOPPED', 'INITIALIZING', 'READY', 'PAPER_TRADING',
    'LIVE_TRADING', 'PAUSED', 'RISK_HALTED', 'ERROR',
)


def compute_system_state(
    db_connected: bool,
    bot_running: bool,
    daily_risk_restricted: bool,
    live_broker_connected: bool = False,
) -> str:
    if not db_connected:
        return 'ERROR'
    if daily_risk_restricted:
        return 'RISK_HALTED'
    if bot_running:
        return 'LIVE_TRADING' if live_broker_connected else 'PAPER_TRADING'
    return 'READY'


def build_health_matrix(
    db_connected: bool,
    candles_count: int = 0,
    models_count: int = 0,
    brain_connected: bool = False,
    brain_days: int = 0,
    risk_restricted: bool = False,
) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    modules = {
        'backend': {'status': 'ONLINE', 'detail': 'Flask serverless/local responding'},
        'database': {'status': 'ONLINE' if db_connected else 'OFFLINE', 'detail': 'Neon PostgreSQL'},
        'market_data': {'status': 'DELAYED' if candles_count > 0 else 'NO_DATA', 'detail': f'Yahoo Finance ({candles_count} candles stored)'},
        'zerodha_auth': {'status': 'NOT_CONNECTED', 'detail': 'Paper trading only — no live broker session'},
        'broker_connectivity': {'status': 'DISABLED', 'detail': 'Live broker orders disabled'},
        'ai_services': {'status': 'PRACTICE_ONLY' if models_count > 0 else 'OFFLINE', 'detail': f'{models_count} models ({brain_days}d history)'},
        'strategy_engine': {'status': 'READY' if brain_connected else 'DEGRADED', 'detail': 'Phases 4-12 Neon Brain'},
        'risk_engine': {'status': 'RESTRICTED' if risk_restricted else 'ACTIVE', 'detail': 'Independent Phase 10/13 gate'},
        'execution_engine': {'status': 'PAPER_ONLY', 'detail': 'Zero live broker execution'},
        'background_workers': {'status': 'MANUAL_LOCAL', 'detail': 'start_market_worker.bat (Windows laptop)'},
    }
    return {'checked_at_utc': now_iso, 'modules': modules}
