"""Phase 2 Day 2 tests for MarketDataProvider and YahooFinanceProvider (fully mocked HTTP)."""
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock

import pytest
import requests

from app import create_app
from app.providers.base import DataStatus, MarketDataProvider, ProviderResponse
from app.providers.config import get_active_provider
from app.providers.yahoo_provider import YahooFinanceProvider


def _mock_resp(status_code=200, json_data=None, raise_json=False):
    resp = MagicMock()
    resp.status_code = status_code
    if raise_json:
        resp.json.side_effect = ValueError('bad json')
    else:
        resp.json.return_value = json_data or {}
    return resp


def _sample_chart_payload(include_null_bar=False):
    ts1 = int(datetime(2026, 12, 24, 3, 45, 0, tzinfo=timezone.utc).timestamp())
    ts2 = int(datetime(2026, 12, 24, 3, 50, 0, tzinfo=timezone.utc).timestamp())
    opens = [1225.0, None if include_null_bar else 1228.0]
    highs = [1230.0, 1232.0]
    lows = [1224.0, 1227.0]
    closes = [1228.5, 1231.0]
    vols = [100000, 120000]
    return {
        'chart': {
            'result': [{
                'meta': {
                    'regularMarketPrice': 1231.0,
                    'chartPreviousClose': 1220.0,
                    'regularMarketVolume': 220000,
                    'regularMarketTime': ts2,
                },
                'timestamp': [ts1, ts2],
                'indicators': {
                    'quote': [{
                        'open': opens,
                        'high': highs,
                        'low': lows,
                        'close': closes,
                        'volume': vols,
                    }]
                }
            }],
            'error': None,
        }
    }


def test_valid_quote_normalization():
    sess = MagicMock()
    sess.get.return_value = _mock_resp(200, _sample_chart_payload())
    provider = YahooFinanceProvider(session=sess, max_requests_per_minute=600)

    resp = provider.get_quote('RELIANCE')
    assert resp.ok is True
    assert resp.status == DataStatus.DELAYED
    assert resp.quote is not None
    assert resp.quote.symbol == 'RELIANCE.NS'
    assert resp.quote.exchange == 'NSE'
    assert resp.quote.price == Decimal('1231.0000')
    assert resp.quote.provider == 'yahoo_finance'


def test_valid_candles_and_null_skipping_never_fabricates():
    sess = MagicMock()
    sess.get.return_value = _mock_resp(200, _sample_chart_payload(include_null_bar=True))
    provider = YahooFinanceProvider(session=sess, max_requests_per_minute=600)

    resp = provider.get_historical_candles('RELIANCE.NS', '5m')
    assert resp.ok is True
    assert len(resp.candles) == 1
    assert resp.metadata['skipped_null'] == 1
    c = resp.candles[0]
    assert c.open == Decimal('1225.0000')
    assert c.close == Decimal('1228.5000')
    assert c.timestamp_utc.tzinfo == timezone.utc
    assert c.to_db_dict('VALID')['symbol'] == 'RELIANCE.NS'


def test_empty_and_malformed_responses():
    sess = MagicMock()
    provider = YahooFinanceProvider(session=sess, max_requests_per_minute=600, max_retries=0)

    # Empty result
    sess.get.return_value = _mock_resp(200, {'chart': {'result': [], 'error': None}})
    r_empty = provider.get_historical_candles('INFY.NS', '5m')
    assert r_empty.status == DataStatus.MISSING
    assert not r_empty.ok

    # Malformed JSON
    sess.get.return_value = _mock_resp(200, raise_json=True)
    r_bad = provider.get_quote('INFY.NS')
    assert r_bad.status == DataStatus.FAILED
    assert not r_bad.ok


def test_rate_limit_retry_then_success():
    sess = MagicMock()
    sess.get.side_effect = [
        _mock_resp(429, {}),
        _mock_resp(200, _sample_chart_payload()),
    ]
    provider = YahooFinanceProvider(
        session=sess,
        max_retries=2,
        backoff_base_seconds=0.01,
        max_requests_per_minute=600,
    )
    resp = provider.get_quote('TCS.NS')
    assert resp.ok is True
    assert provider.stats['rate_limited'] == 1
    assert provider.stats['requests_total'] == 2


def test_timeout_records_failure():
    sess = MagicMock()
    sess.get.side_effect = requests.Timeout('read timed out')
    provider = YahooFinanceProvider(
        session=sess,
        max_retries=1,
        backoff_base_seconds=0.01,
        max_requests_per_minute=600,
    )
    resp = provider.get_quote('HDFCBANK.NS')
    assert resp.status == DataStatus.FAILED
    assert provider.stats['requests_failed'] == 1
    assert 'Network error' in (resp.error_message or '')


def test_provider_interface_substitutable_and_registry():
    class DummyProvider(MarketDataProvider):
        name = 'dummy'
        def get_quote(self, symbol):
            return ProviderResponse(status=DataStatus.VALID, provider='dummy', symbol=symbol)
        def get_historical_candles(self, symbol, timeframe, start=None, end=None):
            return ProviderResponse(status=DataStatus.VALID, provider='dummy', symbol=symbol, timeframe=timeframe)
        def get_latest_candle(self, symbol, timeframe):
            return ProviderResponse(status=DataStatus.VALID, provider='dummy', symbol=symbol, timeframe=timeframe)
        def get_market_status(self):
            return {'is_open': False}
        def health_check(self):
            return {'provider': 'dummy', 'healthy': True}

    dummy = DummyProvider()
    assert dummy.health_check()['healthy'] is True

    default_p = get_active_provider('yahoo_finance')
    assert isinstance(default_p, YahooFinanceProvider)

    with pytest.raises(NotImplementedError):
        get_active_provider('zerodha_kite')
    with pytest.raises(NotImplementedError):
        get_active_provider('upstox')


def test_unsupported_timeframe_and_health_check():
    sess = MagicMock()
    sess.get.return_value = _mock_resp(200, _sample_chart_payload())
    provider = YahooFinanceProvider(session=sess, max_requests_per_minute=600)

    r_tf = provider.get_historical_candles('TCS.NS', '3m')
    assert r_tf.status == DataStatus.UNAVAILABLE

    hc = provider.health_check()
    assert hc['healthy'] is True
    assert hc['provider'] == 'yahoo_finance'


def test_flask_routes_regression():
    app = create_app()
    client = app.test_client()
    for path in ('/', '/bot', '/health'):
        assert client.get(path).status_code == 200
