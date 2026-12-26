"""
Abstract MarketDataProvider interface and normalized internal OHLCV schemas.
All downstream validation, storage, and ML code depend ONLY on these types.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Optional


class DataStatus(str, Enum):
    VALID = 'VALID'
    DELAYED = 'DELAYED'
    MISSING = 'MISSING'
    UNAVAILABLE = 'UNAVAILABLE'
    FAILED = 'FAILED'


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class NormalizedCandle:
    symbol: str
    exchange: str
    timeframe: str
    timestamp_utc: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int
    provider: str
    retrieved_at_utc: datetime = field(default_factory=utcnow)
    is_complete: bool = True

    def to_db_dict(self, validation_status: str = 'PENDING') -> dict[str, Any]:
        return {
            'symbol': self.symbol,
            'timeframe': self.timeframe,
            'timestamp_utc': self.timestamp_utc,
            'open': self.open,
            'high': self.high,
            'low': self.low,
            'close': self.close,
            'volume': int(self.volume),
            'provider': self.provider,
            'validation_status': validation_status,
            'created_at': self.retrieved_at_utc,
            'updated_at': self.retrieved_at_utc,
        }


@dataclass(frozen=True)
class NormalizedQuote:
    symbol: str
    exchange: str
    price: Decimal
    previous_close: Optional[Decimal]
    change_pct: Optional[float]
    volume: int
    timestamp_utc: datetime
    provider: str
    retrieved_at_utc: datetime = field(default_factory=utcnow)
    status: DataStatus = DataStatus.VALID


@dataclass
class ProviderResponse:
    status: DataStatus
    provider: str
    symbol: str
    timeframe: Optional[str] = None
    candles: list[NormalizedCandle] = field(default_factory=list)
    quote: Optional[NormalizedQuote] = None
    error_message: Optional[str] = None
    retrieved_at_utc: datetime = field(default_factory=utcnow)
    latency_ms: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status in (DataStatus.VALID, DataStatus.DELAYED)


class MarketDataProvider(ABC):
    """Pluggable interface for market data sources (Yahoo, Zerodha Kite, Upstox)."""

    name: str = 'base'

    @abstractmethod
    def get_quote(self, symbol: str) -> ProviderResponse:
        raise NotImplementedError

    @abstractmethod
    def get_historical_candles(
        self,
        symbol: str,
        timeframe: str,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> ProviderResponse:
        raise NotImplementedError

    @abstractmethod
    def get_latest_candle(self, symbol: str, timeframe: str) -> ProviderResponse:
        raise NotImplementedError

    @abstractmethod
    def get_market_status(self) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def health_check(self) -> dict[str, Any]:
        raise NotImplementedError
