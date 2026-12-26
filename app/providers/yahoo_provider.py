"""
Yahoo Finance v8 Chart API implementation of MarketDataProvider.
Uses `requests` directly (no extra yfinance dependency) with bounded retries,
timeouts, rate-limit throttling, request budgeting, and strict payload validation.
"""
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Optional
from zoneinfo import ZoneInfo

import requests

from app.providers.base import (
    DataStatus,
    MarketDataProvider,
    NormalizedCandle,
    NormalizedQuote,
    ProviderResponse,
    utcnow,
)

logger = logging.getLogger(__name__)

IST = ZoneInfo('Asia/Kolkata')

# Verified Yahoo Finance interval mapping and practical retention caps
TIMEFRAME_CONFIG: dict[str, dict[str, Any]] = {
    '1m': {'yahoo_interval': '1m', 'max_days': 7, 'default_range': '5d', 'seconds': 60},
    '5m': {'yahoo_interval': '5m', 'max_days': 60, 'default_range': '5d', 'seconds': 300},
    '15m': {'yahoo_interval': '15m', 'max_days': 60, 'default_range': '1mo', 'seconds': 900},
    '1h': {'yahoo_interval': '60m', 'max_days': 730, 'default_range': '3mo', 'seconds': 3600},
    '1d': {'yahoo_interval': '1d', 'max_days': 3650, 'default_range': '1y', 'seconds': 86400},
}


def _to_decimal(val: Any) -> Optional[Decimal]:
    if val is None:
        return None
    try:
        d = Decimal(str(val))
        if not d.is_finite():
            return None
        return d.quantize(Decimal('0.0001'))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _normalize_symbol(symbol: str) -> tuple[str, str]:
    s = (symbol or '').strip().upper()
    if s.startswith('^'):
        return s, 'NSE_INDEX'
    if not s.endswith('.NS') and not s.endswith('.BO'):
        s = f'{s}.NS'
    exchange = 'BSE' if s.endswith('.BO') else 'NSE'
    return s, exchange


class YahooFinanceProvider(MarketDataProvider):
    name = 'yahoo_finance'
    BASE_URL = 'https://query1.finance.yahoo.com/v8/finance/chart'
    FALLBACK_URL = 'https://query2.finance.yahoo.com/v8/finance/chart'

    def __init__(
        self,
        timeout_seconds: float = 5.0,
        max_retries: int = 2,
        backoff_base_seconds: float = 0.4,
        max_requests_per_minute: int = 60,
        max_workers: int = 4,
        session: Optional[requests.Session] = None,
    ):
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.backoff_base_seconds = backoff_base_seconds
        self.max_requests_per_minute = max(1, max_requests_per_minute)
        self.max_workers = max(1, max_workers)
        self._session = session or requests.Session()
        # Note: requests.Session() pre-populates User-Agent with 'python-requests/...',
        # so direct assignment is required (setdefault would leave it unchanged).
        self._session.headers['User-Agent'] = 'Mozilla/5.0'

        self._lock = threading.Lock()
        self._request_timestamps: list[float] = []
        self.stats: dict[str, Any] = {
            'requests_total': 0,
            'requests_ok': 0,
            'requests_failed': 0,
            'rate_limited': 0,
            'last_error': None,
            'last_latency_ms': 0.0,
            'last_success_at': None,
        }

    def _throttle(self) -> None:
        """Enforce configurable per-minute request budget."""
        min_interval = 60.0 / float(self.max_requests_per_minute)
        with self._lock:
            now = time.monotonic()
            cutoff = now - 60.0
            self._request_timestamps = [t for t in self._request_timestamps if t >= cutoff]
            if self._request_timestamps:
                elapsed = now - self._request_timestamps[-1]
                wait = min_interval - elapsed
                if wait > 0:
                    time.sleep(min(wait, 2.0))
            self._request_timestamps.append(time.monotonic())

    def _request_chart(self, symbol: str, params: dict[str, Any]) -> tuple[Optional[dict], DataStatus, Optional[str], float]:
        url = f'{self.BASE_URL}/{symbol}'
        start_t = time.monotonic()
        last_err: Optional[str] = None
        last_status = DataStatus.FAILED

        for attempt in range(self.max_retries + 1):
            self._throttle()
            with self._lock:
                self.stats['requests_total'] += 1
            try:
                resp = self._session.get(url, params=params, timeout=self.timeout_seconds)
                latency_ms = round((time.monotonic() - start_t) * 1000.0, 2)

                if resp.status_code == 429:
                    with self._lock:
                        self.stats['rate_limited'] += 1
                    last_err = 'HTTP 429 rate limit exceeded'
                    last_status = DataStatus.FAILED
                    if attempt < self.max_retries:
                        time.sleep(self.backoff_base_seconds * (2 ** attempt))
                        continue
                    break

                if resp.status_code >= 500:
                    last_err = f'HTTP {resp.status_code} upstream server error'
                    last_status = DataStatus.FAILED
                    if attempt < self.max_retries:
                        time.sleep(self.backoff_base_seconds * (2 ** attempt))
                        continue
                    break

                if resp.status_code == 404:
                    return None, DataStatus.UNAVAILABLE, f'Symbol not found (HTTP 404): {symbol}', latency_ms

                if resp.status_code != 200:
                    return None, DataStatus.FAILED, f'Unexpected HTTP {resp.status_code}', latency_ms

                payload = resp.json()
                chart = payload.get('chart') if isinstance(payload, dict) else None
                if not isinstance(chart, dict):
                    return None, DataStatus.FAILED, 'Malformed payload: missing chart object', latency_ms
                if chart.get('error'):
                    return None, DataStatus.UNAVAILABLE, str(chart['error']), latency_ms
                results = chart.get('result')
                if not results or not isinstance(results, list) or not isinstance(results[0], dict):
                    return None, DataStatus.MISSING, f'Empty chart result for {symbol}', latency_ms

                with self._lock:
                    self.stats['requests_ok'] += 1
                    self.stats['last_latency_ms'] = latency_ms
                    self.stats['last_success_at'] = utcnow().isoformat()
                return results[0], DataStatus.VALID, None, latency_ms

            except (requests.Timeout, requests.ConnectionError) as exc:
                last_err = f'Network error: {exc}'
                last_status = DataStatus.FAILED
                if attempt < self.max_retries:
                    time.sleep(self.backoff_base_seconds * (2 ** attempt))
                    continue
            except ValueError as exc:
                last_err = f'Invalid JSON response: {exc}'
                last_status = DataStatus.FAILED
                break
            except Exception as exc:
                last_err = f'Unexpected provider error: {exc}'
                last_status = DataStatus.FAILED
                break

        latency_ms = round((time.monotonic() - start_t) * 1000.0, 2)
        with self._lock:
            self.stats['requests_failed'] += 1
            self.stats['last_error'] = last_err
            self.stats['last_latency_ms'] = latency_ms
        logger.warning('YahooFinanceProvider request failed for %s: %s', symbol, last_err)
        return None, last_status, last_err, latency_ms

    def get_quote(self, symbol: str) -> ProviderResponse:
        norm_sym, exchange = _normalize_symbol(symbol)
        result, status, err, latency_ms = self._request_chart(norm_sym, {'interval': '1d', 'range': '5d'})
        if result is None:
            return ProviderResponse(
                status=status, provider=self.name, symbol=norm_sym, error_message=err, latency_ms=latency_ms
            )

        meta = result.get('meta') or {}
        price = _to_decimal(meta.get('regularMarketPrice'))
        if price is None or price <= 0:
            return ProviderResponse(
                status=DataStatus.MISSING,
                provider=self.name,
                symbol=norm_sym,
                error_message='Missing or non-positive regularMarketPrice',
                latency_ms=latency_ms,
            )

        prev_close = _to_decimal(meta.get('chartPreviousClose') or meta.get('previousClose'))
        change_pct = None
        if prev_close and prev_close > 0:
            change_pct = round(float((price - prev_close) / prev_close) * 100.0, 2)

        market_ts = meta.get('regularMarketTime')
        ts_utc = datetime.fromtimestamp(int(market_ts), tz=timezone.utc) if market_ts else utcnow()
        vol = int(meta.get('regularMarketVolume') or 0)

        quote = NormalizedQuote(
            symbol=norm_sym,
            exchange=exchange,
            price=price,
            previous_close=prev_close,
            change_pct=change_pct,
            volume=max(0, vol),
            timestamp_utc=ts_utc,
            provider=self.name,
            status=DataStatus.DELAYED,  # Yahoo public feed is not guaranteed real-time exchange tick
        )
        return ProviderResponse(
            status=DataStatus.DELAYED,
            provider=self.name,
            symbol=norm_sym,
            quote=quote,
            latency_ms=latency_ms,
        )

    def get_historical_candles(
        self,
        symbol: str,
        timeframe: str,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> ProviderResponse:
        norm_sym, exchange = _normalize_symbol(symbol)
        tf = timeframe.strip().lower()
        if tf not in TIMEFRAME_CONFIG:
            return ProviderResponse(
                status=DataStatus.UNAVAILABLE,
                provider=self.name,
                symbol=norm_sym,
                timeframe=tf,
                error_message=f'Unsupported timeframe: {timeframe}',
            )

        cfg = TIMEFRAME_CONFIG[tf]
        params: dict[str, Any] = {'interval': cfg['yahoo_interval']}
        now_utc = utcnow()
        if start and end:
            s_utc = start.astimezone(timezone.utc) if start.tzinfo else start.replace(tzinfo=timezone.utc)
            e_utc = end.astimezone(timezone.utc) if end.tzinfo else end.replace(tzinfo=timezone.utc)
            max_start = now_utc - timedelta(days=cfg['max_days'])
            if s_utc < max_start:
                s_utc = max_start
            params['period1'] = int(s_utc.timestamp())
            params['period2'] = int(e_utc.timestamp())
        else:
            params['range'] = cfg['default_range']

        result, status, err, latency_ms = self._request_chart(norm_sym, params)
        if result is None:
            return ProviderResponse(
                status=status,
                provider=self.name,
                symbol=norm_sym,
                timeframe=tf,
                error_message=err,
                latency_ms=latency_ms,
            )

        timestamps = result.get('timestamp') or []
        quotes_list = (result.get('indicators') or {}).get('quote') or []
        if not timestamps or not quotes_list or not isinstance(quotes_list[0], dict):
            return ProviderResponse(
                status=DataStatus.MISSING,
                provider=self.name,
                symbol=norm_sym,
                timeframe=tf,
                error_message='No OHLCV arrays returned',
                latency_ms=latency_ms,
            )

        q = quotes_list[0]
        opens = q.get('open') or []
        highs = q.get('high') or []
        lows = q.get('low') or []
        closes = q.get('close') or []
        volumes = q.get('volume') or []

        retrieved_at = utcnow()
        bar_seconds = int(cfg['seconds'])
        candles: list[NormalizedCandle] = []
        skipped_null = 0

        for i, ts_raw in enumerate(timestamps):
            if ts_raw is None:
                skipped_null += 1
                continue
            o = _to_decimal(opens[i]) if i < len(opens) else None
            h = _to_decimal(highs[i]) if i < len(highs) else None
            l = _to_decimal(lows[i]) if i < len(lows) else None
            c = _to_decimal(closes[i]) if i < len(closes) else None
            # Never fabricate missing prices
            if None in (o, h, l, c):
                skipped_null += 1
                continue
            v_raw = volumes[i] if i < len(volumes) else None
            vol = int(v_raw) if v_raw is not None else 0
            ts_utc = datetime.fromtimestamp(int(ts_raw), tz=timezone.utc)
            is_complete = (ts_utc + timedelta(seconds=bar_seconds)) <= retrieved_at

            candles.append(
                NormalizedCandle(
                    symbol=norm_sym,
                    exchange=exchange,
                    timeframe=tf,
                    timestamp_utc=ts_utc,
                    open=o,
                    high=h,
                    low=l,
                    close=c,
                    volume=vol,
                    provider=self.name,
                    retrieved_at_utc=retrieved_at,
                    is_complete=is_complete,
                )
            )

        if not candles:
            return ProviderResponse(
                status=DataStatus.MISSING,
                provider=self.name,
                symbol=norm_sym,
                timeframe=tf,
                error_message='All returned candles had missing OHLC values',
                latency_ms=latency_ms,
                metadata={'skipped_null': skipped_null},
            )

        return ProviderResponse(
            status=DataStatus.DELAYED,
            provider=self.name,
            symbol=norm_sym,
            timeframe=tf,
            candles=candles,
            latency_ms=latency_ms,
            metadata={'skipped_null': skipped_null, 'count': len(candles), 'max_retention_days': cfg['max_days']},
        )

    def get_latest_candle(self, symbol: str, timeframe: str) -> ProviderResponse:
        resp = self.get_historical_candles(symbol, timeframe)
        if not resp.ok or not resp.candles:
            return resp
        resp.candles = [resp.candles[-1]]
        return resp

    def fetch_batch(self, symbols: list[str], timeframe: str) -> list[ProviderResponse]:
        """Bounded-concurrency batch fetch respecting provider request budget."""
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            return list(pool.map(lambda s: self.get_historical_candles(s, timeframe), symbols))

    def get_market_status(self) -> dict[str, Any]:
        now_ist = datetime.now(IST)
        minutes = now_ist.hour * 60 + now_ist.minute
        is_weekday = now_ist.weekday() < 5
        is_open = is_weekday and (9 * 60 + 15 <= minutes < 15 * 60 + 30)
        return {
            'exchange': 'NSE',
            'timezone': 'Asia/Kolkata',
            'timestamp_ist': now_ist.strftime('%Y-%m-%d %H:%M:%S'),
            'is_open': is_open,
            'session': 'REGULAR' if is_open else 'CLOSED',
        }

    def health_check(self) -> dict[str, Any]:
        resp = self.get_quote('^NSEI')
        return {
            'provider': self.name,
            'healthy': resp.ok,
            'status': resp.status.value,
            'latency_ms': resp.latency_ms,
            'error': resp.error_message,
            'stats': dict(self.stats),
        }
