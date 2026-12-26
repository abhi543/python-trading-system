"""
Provider configuration & registry.
Prepared for future broker integrations (Zerodha Kite Connect, Upstox) without
implementing broker SDKs in Phase 2.
"""
import os
from typing import Any

from app.providers.base import MarketDataProvider
from app.providers.yahoo_provider import YahooFinanceProvider

PROVIDER_CONFIG: dict[str, dict[str, Any]] = {
    'yahoo_finance': {
        'enabled': True,
        'requires_credentials': False,
        'notes': 'Default Phase 2 public chart API adapter (delayed/unofficial).',
    },
    'zerodha_kite': {
        'enabled': False,
        'requires_credentials': True,
        'env_keys': ['KITE_API_KEY', 'KITE_ACCESS_TOKEN'],
        'notes': 'Future Phase integration — not implemented in Phase 2.',
    },
    'upstox': {
        'enabled': False,
        'requires_credentials': True,
        'env_keys': ['UPSTOX_API_KEY', 'UPSTOX_ACCESS_TOKEN'],
        'notes': 'Future Phase integration — not implemented in Phase 2.',
    },
}


def get_active_provider(provider_name: str | None = None) -> MarketDataProvider:
    selected = (provider_name or os.environ.get('MARKET_DATA_PROVIDER') or 'yahoo_finance').strip().lower()
    if selected == 'yahoo_finance':
        return YahooFinanceProvider(
            timeout_seconds=float(os.environ.get('YAHOO_TIMEOUT_SECONDS', 5.0)),
            max_retries=int(os.environ.get('YAHOO_MAX_RETRIES', 2)),
            max_requests_per_minute=int(os.environ.get('YAHOO_MAX_RPM', 60)),
            max_workers=int(os.environ.get('YAHOO_MAX_WORKERS', 4)),
        )
    if selected in ('zerodha_kite', 'upstox'):
        raise NotImplementedError(f"Provider '{selected}' is reserved for a future phase and not implemented in Phase 2.")
    raise ValueError(f"Unknown market data provider: '{selected}'")
