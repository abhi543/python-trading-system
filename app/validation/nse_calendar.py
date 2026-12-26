"""
Configurable NSE trading calendar for market-session validation.
Uses Asia/Kolkata (IST) for session boundaries (09:15-15:30) and supports
explicit exchange holidays and special trading sessions (e.g., Muhurat trading).
"""
from datetime import date, datetime, time, timedelta
from typing import Iterable, Optional
from zoneinfo import ZoneInfo

IST = ZoneInfo('Asia/Kolkata')
UTC = ZoneInfo('UTC')

# Baseline NSE equity market holidays (configurable/extendable per year).
# Always verify against the annual NSE circular before live trading.
DEFAULT_NSE_HOLIDAYS: set[date] = {
    date(2026, 1, 26),   # Republic Day
    date(2026, 3, 3),    # Holi
    date(2026, 3, 26),   # Shri Ram Navami
    date(2026, 3, 31),   # Mahavir Jayanti
    date(2026, 4, 3),    # Good Friday
    date(2026, 4, 14),   # Dr. Baba Saheb Ambedkar Jayanti
    date(2026, 5, 1),    # Maharashtra Day
    date(2026, 5, 28),   # Bakri Id
    date(2026, 6, 26),   # Muharram
    date(2026, 9, 14),   # Ganesh Chaturthi
    date(2026, 10, 2),   # Mahatma Gandhi Jayanti
    date(2026, 10, 20),  # Dussehra
    date(2026, 11, 10),  # Diwali Balipratipada
    date(2026, 11, 24),  # Prakash Gurpurb Sri Guru Nanak Dev
    date(2026, 12, 25),  # Christmas
}

REGULAR_OPEN = time(9, 15)
REGULAR_CLOSE = time(15, 30)


class NSECalendar:
    def __init__(
        self,
        holidays: Optional[Iterable[date]] = None,
        special_sessions: Optional[dict[date, tuple[time, time]]] = None,
    ):
        self.holidays: set[date] = set(DEFAULT_NSE_HOLIDAYS if holidays is None else holidays)
        # Optional map of date -> (open_time_ist, close_time_ist) for Muhurat/special sessions
        self.special_sessions: dict[date, tuple[time, time]] = dict(special_sessions or {})

    def is_holiday(self, day: date) -> bool:
        return day in self.holidays and day not in self.special_sessions

    def is_trading_day(self, day: date) -> bool:
        if day in self.special_sessions:
            return True
        if day.weekday() >= 5:
            return False
        return day not in self.holidays

    def get_session_bounds_ist(self, day: date) -> Optional[tuple[datetime, datetime]]:
        if not self.is_trading_day(day):
            return None
        open_t, close_t = self.special_sessions.get(day, (REGULAR_OPEN, REGULAR_CLOSE))
        start_ist = datetime.combine(day, open_t, tzinfo=IST)
        end_ist = datetime.combine(day, close_t, tzinfo=IST)
        return start_ist, end_ist

    def is_within_session(self, ts_utc: datetime, timeframe_seconds: int = 300) -> bool:
        """
        True if a candle starting at `ts_utc` falls inside a valid NSE session.
        For daily candles (86400s), checks only that the IST date is a trading day.
        """
        ts_ist = ts_utc.astimezone(IST)
        bounds = self.get_session_bounds_ist(ts_ist.date())
        if bounds is None:
            return False
        if timeframe_seconds >= 86400:
            return True
        start_ist, end_ist = bounds
        return start_ist <= ts_ist < end_ist

    def expected_session_bars_utc(self, day: date, timeframe_seconds: int) -> list[datetime]:
        """Returns all expected bar-start timestamps in UTC for a given IST trading day."""
        bounds = self.get_session_bounds_ist(day)
        if bounds is None:
            return []
        start_ist, end_ist = bounds
        if timeframe_seconds >= 86400:
            return [start_ist.astimezone(UTC)]
        bars: list[datetime] = []
        cur = start_ist
        step = timedelta(seconds=timeframe_seconds)
        while cur < end_ist:
            bars.append(cur.astimezone(UTC))
            cur += step
        return bars
