"""Honest Market Data Provider Capability Assessment (Phase 23)."""
from __future__ import annotations

from typing import Any


def assess_provider_capabilities(provider: str = 'YAHOO_FINANCE') -> dict[str, Any]:
    p = (provider or 'YAHOO_FINANCE').upper()
    if p in ('YAHOO', 'YAHOO_FINANCE'):
        return {
            'provider': 'YAHOO_FINANCE',
            'level_1_quotes': {'status': 'UNAVAILABLE', 'detail': 'No live bid/ask/spread or best bid/ask qty'},
            'level_2_order_book': {'status': 'UNAVAILABLE', 'detail': 'No market depth or order-book imbalance'},
            'trade_level_ticks': {'status': 'UNAVAILABLE', 'detail': 'No individual trade prints or side tags'},
            'historical_ohlcv': {'status': 'AVAILABLE_DELAYED', 'detail': '5-minute delayed OHLCV bars (nifty50_v1)'},
            'vwap_proxy': {'status': 'DERIVED_FROM_OHLCV', 'detail': 'Bar-based typical-price × volume VWAP'},
            'volume_profile_proxy': {'status': 'DERIVED_FROM_OHLCV', 'detail': 'Bar-based POC/VAH/VAL (not tick profile)'},
            'buy_sell_pressure': {'status': 'PROXY_OHLCV', 'detail': 'Candle close-location proxy (NOT true order flow)'},
            'institutional_identity': {'status': 'UNAVAILABLE', 'detail': 'Cannot identify institutions from OHLCV'},
        }
    return {
        'provider': p,
        'level_1_quotes': {'status': 'UNVERIFIED'},
        'level_2_order_book': {'status': 'UNVERIFIED'},
        'trade_level_ticks': {'status': 'UNVERIFIED'},
        'historical_ohlcv': {'status': 'UNVERIFIED'},
    }
