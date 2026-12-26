"""Phase 2 Days 3-4 unit tests for NSECalendar and CandleValidator."""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from app.providers.base import NormalizedCandle
from app.validation import CandleValidator, NSECalendar, ValidationStatus


def _candle(
    ts_utc: datetime,
    o='100.0000',
    h='102.0000',
    l='99.0000',
    c='101.0000',
    v=1000,
    symbol='RELIANCE.NS',
    timeframe='5m',
    is_complete=True,
) -> NormalizedCandle:
    return NormalizedCandle(
        symbol=symbol,
        exchange='NSE',
        timeframe=timeframe,
        timestamp_utc=ts_utc,
        open=Decimal(o),
        high=Decimal(h),
        low=Decimal(l),
        close=Decimal(c),
        volume=v,
        provider='yahoo_finance',
        is_complete=is_complete,
    )


def test_utc_ist_session_boundaries_and_holidays():
    cal = NSECalendar()
    # 2026-12-24 is Thursday (trading day)
    # 09:15 IST = 03:45 UTC
    assert cal.is_within_session(datetime(2026, 12, 24, 3, 45, tzinfo=timezone.utc), 300) is True
    # 09:10 IST = 03:40 UTC (before open)
    assert cal.is_within_session(datetime(2026, 12, 24, 3, 40, tzinfo=timezone.utc), 300) is False
    # 15:30 IST = 10:00 UTC (at close, exclusive)
    assert cal.is_within_session(datetime(2026, 12, 24, 10, 0, tzinfo=timezone.utc), 300) is False
    # Christmas 2026-12-25 (holiday)
    assert cal.is_holiday(date(2026, 12, 25)) is True
    assert cal.is_within_session(datetime(2026, 12, 25, 4, 0, tzinfo=timezone.utc), 300) is False
    # Weekend 2026-12-26 (Saturday)
    assert cal.is_trading_day(date(2026, 12, 26)) is False
    # Special session override (e.g. Muhurat session)
    special = NSECalendar(special_sessions={date(2026, 11, 8): (time(18, 0), time(19, 0))})
    assert special.is_trading_day(date(2026, 11, 8)) is True
    assert special.is_within_session(datetime(2026, 11, 8, 12, 45, tzinfo=timezone.utc), 300) is True
    # 75 x 5m bars in a regular NSE session (09:15 to 15:30 = 375 min)
    assert len(cal.expected_session_bars_utc(date(2026, 12, 24), 300)) == 75


def test_ohlc_invariants_and_future_timestamp():
    validator = CandleValidator()
    now = datetime(2026, 12, 24, 6, 0, tzinfo=timezone.utc)
    bad_candles = [
        _candle(datetime(2026, 12, 24, 4, 0, tzinfo=timezone.utc), h='98.0', l='99.0'),   # high < low
        _candle(datetime(2026, 12, 24, 4, 5, tzinfo=timezone.utc), o='105.0', h='102.0'), # high < open
        _candle(datetime(2026, 12, 24, 4, 10, tzinfo=timezone.utc), c='95.0', l='99.0'),  # low > close
        _candle(datetime(2026, 12, 24, 4, 15, tzinfo=timezone.utc), o='0.0'),             # non-positive
        _candle(datetime(2026, 12, 24, 4, 20, tzinfo=timezone.utc), v=-5),                # negative volume
        _candle(datetime(2026, 12, 24, 7, 0, tzinfo=timezone.utc)),                       # future ts
        _candle(datetime(2026, 12, 25, 4, 0, tzinfo=timezone.utc)),                       # holiday
    ]
    report = validator.validate_batch(bad_candles, now_utc=now, check_missing=False, check_stale=False)
    assert report.invalid_count == 7
    assert report.valid_count == 0


def test_duplicates_and_conflicting_duplicates():
    validator = CandleValidator()
    ts = datetime(2026, 12, 24, 4, 0, tzinfo=timezone.utc)
    now = datetime(2026, 12, 24, 6, 0, tzinfo=timezone.utc)
    candles = [
        _candle(ts, c='101.0000'),
        _candle(ts, c='101.0000'),  # exact duplicate
        _candle(ts, c='101.9000'),  # conflicting duplicate
    ]
    report = validator.validate_batch(candles, now_utc=now, check_missing=False, check_stale=False)
    assert report.valid_count == 1
    assert report.duplicate_count == 2
    assert any('Conflicting' in i.reason for i in report.flagged_records)


def test_unfinished_candle_excluded_from_finalized():
    validator = CandleValidator()
    ts_done = datetime(2026, 12, 24, 4, 0, tzinfo=timezone.utc)
    ts_open = datetime(2026, 12, 24, 4, 5, tzinfo=timezone.utc)
    now = datetime(2026, 12, 24, 4, 7, tzinfo=timezone.utc)  # ts_open ends at 04:10

    report = validator.validate_batch(
        [_candle(ts_done), _candle(ts_open)],
        now_utc=now,
        check_missing=False,
        check_stale=False,
    )
    assert report.valid_count == 1
    assert report.unfinished_count == 1
    assert report.candle_statuses[('RELIANCE.NS', '5m', ts_open)] == ValidationStatus.UNFINISHED.value


def test_volume_spike_and_corporate_action_flagged_but_retained():
    validator = CandleValidator(volume_spike_multiplier=25.0, corp_action_gap_pct=15.0)
    base = datetime(2026, 12, 24, 3, 45, tzinfo=timezone.utc)
    candles = [_candle(base + timedelta(minutes=5 * i), v=1000) for i in range(6)]
    # Bar 6: 40x median volume spike (retained, flagged)
    ts_spike = base + timedelta(minutes=30)
    candles.append(_candle(ts_spike, v=40000))
    # Bar 7: 25% price discontinuity (possible split/bonus/event; retained, flagged)
    ts_gap = base + timedelta(minutes=35)
    candles.append(_candle(ts_gap, o='75.0', h='76.0', l='74.0', c='75.0', v=1000))

    now = base + timedelta(hours=2)
    report = validator.validate_batch(candles, now_utc=now, check_missing=False, check_stale=False)
    assert report.valid_count == 8
    assert report.suspicious_volume_count == 1
    assert report.corporate_action_flags == 1
    assert report.candle_statuses[('RELIANCE.NS', '5m', ts_spike)] == ValidationStatus.SUSPICIOUS_VOLUME.value
    assert report.candle_statuses[('RELIANCE.NS', '5m', ts_gap)] == ValidationStatus.CORPORATE_ACTION_SUSPECT.value


def test_missing_intervals_and_stale_feed():
    validator = CandleValidator()
    # Provide only 09:15 and 09:25 IST; 09:20 IST is missing
    c1 = _candle(datetime(2026, 12, 24, 3, 45, tzinfo=timezone.utc))
    c2 = _candle(datetime(2026, 12, 24, 3, 55, tzinfo=timezone.utc))
    # Current time 10:00 IST (04:30 UTC) -> latest candle 09:25 is 35 min old (>10m tolerance)
    now = datetime(2026, 12, 24, 4, 30, tzinfo=timezone.utc)

    report = validator.validate_batch([c1, c2], now_utc=now, check_missing=True, check_stale=True)
    assert datetime(2026, 12, 24, 3, 50, tzinfo=timezone.utc) in report.missing_intervals
    assert report.stale_count == 1
    summary = report.to_summary_dict()
    assert summary['valid_candles'] == 2
    assert summary['stale_records'] == 1
