"""
Candle Validation Engine for Phase 2 Data Engineering.
Validates every ingested NormalizedCandle before database upsert:
- UTC normalization & IST market-session boundaries / holidays
- OHLC invariants & non-negative volume
- Duplicate & conflicting duplicate detection
- Missing intraday interval detection
- Stale feed detection
- Abnormal volume flagging (>25x rolling median; retained, not dropped)
- Unfinished candle detection (never treated as finalized)
- Corporate-action discontinuity flagging (retained, not auto-deleted)
"""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from enum import Enum
from statistics import median
from typing import Optional

from app.providers.base import NormalizedCandle
from app.providers.yahoo_provider import TIMEFRAME_CONFIG
from app.validation.nse_calendar import IST, NSECalendar


class ValidationStatus(str, Enum):
    VALID = 'VALID'
    INVALID = 'INVALID'
    DUPLICATE = 'DUPLICATE'
    UNFINISHED = 'UNFINISHED'
    SUSPICIOUS_VOLUME = 'SUSPICIOUS_VOLUME'
    CORPORATE_ACTION_SUSPECT = 'CORPORATE_ACTION_SUSPECT'
    STALE = 'STALE'


@dataclass
class ValidationIssue:
    symbol: str
    timeframe: str
    timestamp_utc: Optional[datetime]
    status: ValidationStatus
    reason: str


@dataclass
class ValidationReport:
    total_received: int = 0
    valid_count: int = 0
    invalid_count: int = 0
    duplicate_count: int = 0
    missing_intervals: list[datetime] = field(default_factory=list)
    stale_count: int = 0
    suspicious_volume_count: int = 0
    unfinished_count: int = 0
    corporate_action_flags: int = 0
    valid_candles: list[NormalizedCandle] = field(default_factory=list)
    flagged_records: list[ValidationIssue] = field(default_factory=list)
    candle_statuses: dict[tuple[str, str, datetime], str] = field(default_factory=dict)

    def to_summary_dict(self) -> dict:
        return {
            'total_received': self.total_received,
            'valid_candles': self.valid_count,
            'invalid_candles': self.invalid_count,
            'duplicate_candles': self.duplicate_count,
            'missing_intervals': len(self.missing_intervals),
            'stale_records': self.stale_count,
            'suspicious_volume_records': self.suspicious_volume_count,
            'unfinished_candles': self.unfinished_count,
            'corporate_action_flags': self.corporate_action_flags,
        }


class CandleValidator:
    def __init__(
        self,
        calendar: Optional[NSECalendar] = None,
        volume_spike_multiplier: float = 25.0,
        volume_median_window: int = 20,
        corp_action_gap_pct: float = 15.0,
        future_skew_seconds: int = 60,
    ):
        self.calendar = calendar or NSECalendar()
        self.volume_spike_multiplier = volume_spike_multiplier
        self.volume_median_window = volume_median_window
        self.corp_action_gap_pct = corp_action_gap_pct
        self.future_skew_seconds = future_skew_seconds

    @staticmethod
    def _ensure_utc(ts: Optional[datetime]) -> Optional[datetime]:
        if ts is None or not isinstance(ts, datetime):
            return None
        if ts.tzinfo is None:
            return ts.replace(tzinfo=timezone.utc)
        return ts.astimezone(timezone.utc)

    @staticmethod
    def _tf_seconds(timeframe: str) -> int:
        tf = (timeframe or '').strip().lower()
        return int(TIMEFRAME_CONFIG.get(tf, {}).get('seconds', 300))

    @staticmethod
    def _check_ohlc(c: NormalizedCandle) -> Optional[str]:
        if c.open <= 0 or c.high <= 0 or c.low <= 0 or c.close <= 0:
            return 'Non-positive OHLC price'
        if c.high < c.low:
            return 'High is lower than low'
        if c.high < max(c.open, c.close):
            return 'High is lower than open or close'
        if c.low > min(c.open, c.close):
            return 'Low is greater than open or close'
        if c.volume < 0:
            return 'Negative volume'
        return None

    def validate_batch(
        self,
        candles: list[NormalizedCandle],
        now_utc: Optional[datetime] = None,
        check_missing: bool = True,
        check_stale: bool = True,
    ) -> ValidationReport:
        now = self._ensure_utc(now_utc) or datetime.now(timezone.utc)
        report = ValidationReport(total_received=len(candles))

        seen: dict[tuple[str, str, datetime], NormalizedCandle] = {}
        accepted: list[NormalizedCandle] = []

        for raw in candles:
            ts_utc = self._ensure_utc(raw.timestamp_utc)
            if ts_utc is None:
                report.invalid_count += 1
                report.flagged_records.append(
                    ValidationIssue(raw.symbol, raw.timeframe, None, ValidationStatus.INVALID, 'Missing/invalid timestamp')
                )
                continue

            tf_sec = self._tf_seconds(raw.timeframe)

            # Future timestamp check
            if ts_utc > now + timedelta(seconds=self.future_skew_seconds):
                report.invalid_count += 1
                report.flagged_records.append(
                    ValidationIssue(raw.symbol, raw.timeframe, ts_utc, ValidationStatus.INVALID, 'Future timestamp')
                )
                continue

            # Trading session & holiday check
            if not self.calendar.is_within_session(ts_utc, tf_sec):
                report.invalid_count += 1
                report.flagged_records.append(
                    ValidationIssue(
                        raw.symbol, raw.timeframe, ts_utc, ValidationStatus.INVALID,
                        'Timestamp outside NSE session or on holiday/weekend'
                    )
                )
                continue

            # OHLC invariants
            ohlc_err = self._check_ohlc(raw)
            if ohlc_err:
                report.invalid_count += 1
                report.flagged_records.append(
                    ValidationIssue(raw.symbol, raw.timeframe, ts_utc, ValidationStatus.INVALID, ohlc_err)
                )
                continue

            # Duplicate & conflicting duplicate detection
            key = (raw.symbol, raw.timeframe, ts_utc)
            if key in seen:
                prev = seen[key]
                conflict = (
                    prev.open != raw.open or prev.high != raw.high
                    or prev.low != raw.low or prev.close != raw.close
                    or prev.volume != raw.volume
                )
                report.duplicate_count += 1
                reason = 'Conflicting duplicate candle' if conflict else 'Duplicate candle'
                report.flagged_records.append(
                    ValidationIssue(raw.symbol, raw.timeframe, ts_utc, ValidationStatus.DUPLICATE, reason)
                )
                continue
            seen[key] = raw

            # Unfinished candle check: retain flag, exclude from finalized valid_candles
            bar_end = ts_utc + timedelta(seconds=tf_sec)
            if (not raw.is_complete) or (bar_end > now):
                report.unfinished_count += 1
                report.candle_statuses[key] = ValidationStatus.UNFINISHED.value
                report.flagged_records.append(
                    ValidationIssue(raw.symbol, raw.timeframe, ts_utc, ValidationStatus.UNFINISHED, 'Candle still forming')
                )
                continue

            # Normalize timestamp to UTC on retained candle if needed
            norm_candle = raw if raw.timestamp_utc.tzinfo == timezone.utc else NormalizedCandle(
                symbol=raw.symbol,
                exchange=raw.exchange,
                timeframe=raw.timeframe,
                timestamp_utc=ts_utc,
                open=raw.open,
                high=raw.high,
                low=raw.low,
                close=raw.close,
                volume=raw.volume,
                provider=raw.provider,
                retrieved_at_utc=self._ensure_utc(raw.retrieved_at_utc) or now,
                is_complete=True,
            )
            accepted.append(norm_candle)

        # Sort chronologically per (symbol, timeframe) for rolling volume, gap, corp-action checks
        grouped: dict[tuple[str, str], list[NormalizedCandle]] = defaultdict(list)
        for c in accepted:
            grouped[(c.symbol, c.timeframe)].append(c)

        for (sym, tf), series in grouped.items():
            series.sort(key=lambda x: x.timestamp_utc)
            tf_sec = self._tf_seconds(tf)
            recent_vols: list[int] = []
            prev_close: Optional[Decimal] = None
            present_ts = {c.timestamp_utc for c in series}

            for c in series:
                key = (c.symbol, c.timeframe, c.timestamp_utc)
                status = ValidationStatus.VALID

                # Corporate-action discontinuity check (retain candle, flag for review)
                if prev_close is not None and prev_close > 0:
                    jump_pct = abs(float((c.close - prev_close) / prev_close)) * 100.0
                    if jump_pct >= self.corp_action_gap_pct:
                        status = ValidationStatus.CORPORATE_ACTION_SUSPECT
                        report.corporate_action_flags += 1
                        report.flagged_records.append(
                            ValidationIssue(
                                sym, tf, c.timestamp_utc, status,
                                f'Price discontinuity {jump_pct:.2f}% (possible split/bonus/event)'
                            )
                        )

                # Abnormal volume check (>25x rolling median; retain candle, flag)
                if len(recent_vols) >= 5:
                    med_vol = median(recent_vols[-self.volume_median_window:])
                    if med_vol > 0 and c.volume > med_vol * self.volume_spike_multiplier:
                        if status == ValidationStatus.VALID:
                            status = ValidationStatus.SUSPICIOUS_VOLUME
                        report.suspicious_volume_count += 1
                        report.flagged_records.append(
                            ValidationIssue(
                                sym, tf, c.timestamp_utc, ValidationStatus.SUSPICIOUS_VOLUME,
                                f'Volume {c.volume} exceeds {self.volume_spike_multiplier:.0f}x median ({med_vol:.0f})'
                            )
                        )

                recent_vols.append(c.volume)
                prev_close = c.close
                report.candle_statuses[key] = status.value
                report.valid_candles.append(c)
                report.valid_count += 1

            # Missing intraday candle detection within each observed IST trading day
            if check_missing and tf_sec < 86400 and series:
                days = sorted({c.timestamp_utc.astimezone(IST).date() for c in series})
                for day in days:
                    expected = self.calendar.expected_session_bars_utc(day, tf_sec)
                    for exp_ts in expected:
                        if exp_ts + timedelta(seconds=tf_sec) <= now and exp_ts not in present_ts:
                            report.missing_intervals.append(exp_ts)

            # Stale feed check (only during active market hours)
            if check_stale and series and self.calendar.is_within_session(now, tf_sec):
                latest_ts = series[-1].timestamp_utc
                if (now - latest_ts) > timedelta(seconds=tf_sec * 2):
                    report.stale_count += 1
                    report.flagged_records.append(
                        ValidationIssue(
                            sym, tf, latest_ts, ValidationStatus.STALE,
                            f'Latest candle older than {tf_sec * 2}s tolerance'
                        )
                    )

        return report
