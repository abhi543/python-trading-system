"""
Structured market-data ingestion and resumable historical backfill service.
Orchestrates: MarketDataProvider -> CandleValidator -> PostgreSQL/SQLite upserts -> SystemHealth.
"""
import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any, Optional

from app.database import get_db_session, upsert_rows
from app.models.data_engineering import HistoricalCandle, MarketIndex, SystemHealth
from app.models.trading import NIFTY_50_DEFAULT
from app.providers.base import MarketDataProvider
from app.providers.config import get_active_provider
from app.validation import CandleValidator, NSECalendar

logger = logging.getLogger(__name__)

TARGET_INDICES = ['^NSEI', '^NSEBANK', '^CNXIT', '^CNXAUTO', '^CNXPHARMA', '^CNXFMCG', '^CNXMETAL']
DEFAULT_TIMEFRAMES = ('1m', '5m', '15m', '1h', '1d')


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _log_event(event: str, **fields: Any) -> None:
    payload = {'event': event, 'ts_utc': _utcnow().isoformat(), **fields}
    logger.info(json.dumps(payload, default=str))


class IngestionService:
    def __init__(
        self,
        provider: Optional[MarketDataProvider] = None,
        validator: Optional[CandleValidator] = None,
        calendar: Optional[NSECalendar] = None,
    ):
        self.calendar = calendar or NSECalendar()
        self.provider = provider or get_active_provider()
        self.validator = validator or CandleValidator(calendar=self.calendar)

    def _record_health(
        self,
        component: str,
        status: str,
        database_uri: Optional[str] = None,
        error_message: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
        succeeded: bool = True,
    ) -> None:
        now = _utcnow()
        row = {
            'component': component,
            'status': status,
            'last_success_at': now if succeeded else None,
            'last_failure_at': None if succeeded else now,
            'error_message': error_message,
            'metadata': metadata or {},
            'updated_at': now,
        }
        update_cols = ['status', 'error_message', 'metadata', 'updated_at']
        update_cols.append('last_success_at' if succeeded else 'last_failure_at')
        with get_db_session(database_uri) as session:
            upsert_rows(session, SystemHealth, [row], ['component'], update_cols)

    def _ingest_one(
        self,
        symbol: str,
        timeframe: str,
        is_index: bool = False,
        database_uri: Optional[str] = None,
        now_utc: Optional[datetime] = None,
        check_missing: bool = False,
    ) -> dict[str, Any]:
        resp = self.provider.get_historical_candles(symbol, timeframe)
        if not resp.ok or not resp.candles:
            return {
                'symbol': symbol,
                'timeframe': timeframe,
                'ok': False,
                'status': resp.status.value,
                'error': resp.error_message,
                'received': 0,
                'upserted': 0,
                'validation': {},
            }

        report = self.validator.validate_batch(
            resp.candles,
            now_utc=now_utc,
            check_missing=check_missing,
            check_stale=True,
        )

        rows = []
        for c in report.valid_candles:
            v_status = report.candle_statuses.get((c.symbol, c.timeframe, c.timestamp_utc), 'VALID')
            if is_index:
                rows.append({
                    'symbol': c.symbol,
                    'timeframe': c.timeframe,
                    'timestamp_utc': c.timestamp_utc,
                    'open': c.open,
                    'high': c.high,
                    'low': c.low,
                    'close': c.close,
                    'volume': int(c.volume),
                    'provider': c.provider,
                })
            else:
                rows.append(c.to_db_dict(validation_status=v_status))

        upserted = 0
        if rows:
            with get_db_session(database_uri) as session:
                if is_index:
                    upserted = upsert_rows(
                        session, MarketIndex, rows,
                        ['symbol', 'timeframe', 'timestamp_utc'],
                        ['open', 'high', 'low', 'close', 'volume', 'provider'],
                    )
                else:
                    upserted = upsert_rows(
                        session, HistoricalCandle, rows,
                        ['symbol', 'timeframe', 'timestamp_utc'],
                        ['open', 'high', 'low', 'close', 'volume', 'provider', 'validation_status', 'updated_at'],
                    )

        return {
            'symbol': symbol,
            'timeframe': timeframe,
            'ok': True,
            'status': resp.status.value,
            'error': None,
            'received': len(resp.candles),
            'upserted': upserted,
            'validation': report.to_summary_dict(),
        }

    def run_ingestion_cycle(
        self,
        symbols: Optional[list[str]] = None,
        indices: Optional[list[str]] = None,
        timeframes: tuple[str, ...] = ('5m',),
        force: bool = False,
        database_uri: Optional[str] = None,
        now_utc: Optional[datetime] = None,
    ) -> dict[str, Any]:
        """Single controlled 5-minute market-data ingestion cycle."""
        now = now_utc or _utcnow()
        t0 = time.monotonic()
        _log_event('job_started', job='ingestion_cycle', timeframes=list(timeframes))

        if not force and not self.calendar.is_within_session(now, 300):
            summary = {'skipped': True, 'reason': 'NSE market closed', 'duration_ms': 0.0}
            _log_event('job_completed', job='ingestion_cycle', **summary)
            return summary

        target_stocks = symbols if symbols is not None else NIFTY_50_DEFAULT[:50]
        target_idxs = indices if indices is not None else TARGET_INDICES

        succeeded = []
        failed = []
        total_received = 0
        total_upserted = 0
        total_invalid = 0

        for tf in timeframes:
            for sym in target_stocks:
                res = self._ingest_one(sym, tf, is_index=False, database_uri=database_uri, now_utc=now)
                total_received += res['received']
                total_upserted += res['upserted']
                total_invalid += int(res['validation'].get('invalid_candles', 0))
                (succeeded if res['ok'] else failed).append(f"{sym}:{tf}" if not res['ok'] else f"{sym}:{tf}")
                if not res['ok']:
                    succeeded.pop()
            for idx_sym in target_idxs:
                res = self._ingest_one(idx_sym, tf, is_index=True, database_uri=database_uri, now_utc=now)
                total_received += res['received']
                total_upserted += res['upserted']
                total_invalid += int(res['validation'].get('invalid_candles', 0))
                if res['ok']:
                    succeeded.append(f"{idx_sym}:{tf}")
                else:
                    failed.append(f"{idx_sym}:{tf}")

        duration_ms = round((time.monotonic() - t0) * 1000.0, 2)
        status = 'OK' if not failed else ('DEGRADED' if succeeded else 'DOWN')
        summary = {
            'skipped': False,
            'status': status,
            'succeeded_count': len(succeeded),
            'failed_count': len(failed),
            'failed_items': failed,
            'records_received': total_received,
            'records_upserted': total_upserted,
            'validation_failures': total_invalid,
            'duration_ms': duration_ms,
        }
        self._record_health(
            'ingestion_worker',
            status=status,
            database_uri=database_uri,
            error_message=None if not failed else f'{len(failed)} symbol/timeframe fetches failed',
            metadata=summary,
            succeeded=(status != 'DOWN'),
        )
        _log_event('job_completed', job='ingestion_cycle', **summary)
        return summary

    def run_backfill(
        self,
        symbols: Optional[list[str]] = None,
        indices: Optional[list[str]] = None,
        timeframes: tuple[str, ...] = DEFAULT_TIMEFRAMES,
        resume_file: Optional[str] = None,
        database_uri: Optional[str] = None,
        now_utc: Optional[datetime] = None,
    ) -> dict[str, Any]:
        """Resumable historical backfill across approved universe and timeframes."""
        t0 = time.monotonic()
        completed_keys: set[str] = set()
        if resume_file and os.path.exists(resume_file):
            with open(resume_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                completed_keys = set(data.get('completed', []))

        target_stocks = symbols if symbols is not None else NIFTY_50_DEFAULT[:50]
        target_idxs = indices if indices is not None else TARGET_INDICES

        unavailable: list[dict[str, Any]] = []
        total_upserted = 0
        total_skipped_resume = 0

        def _save_progress():
            if not resume_file:
                return
            os.makedirs(os.path.dirname(resume_file) or '.', exist_ok=True)
            with open(resume_file, 'w', encoding='utf-8') as f:
                json.dump({'completed': sorted(completed_keys), 'updated_at': _utcnow().isoformat()}, f, indent=2)

        for tf in timeframes:
            for sym, is_idx in ([(s, False) for s in target_stocks] + [(i, True) for i in target_idxs]):
                key = f'{sym}:{tf}'
                if key in completed_keys:
                    total_skipped_resume += 1
                    continue
                res = self._ingest_one(sym, tf, is_index=is_idx, database_uri=database_uri, now_utc=now_utc, check_missing=True)
                if res['ok']:
                    completed_keys.add(key)
                    total_upserted += res['upserted']
                    _save_progress()
                else:
                    unavailable.append({'symbol': sym, 'timeframe': tf, 'status': res['status'], 'error': res['error']})

        duration_ms = round((time.monotonic() - t0) * 1000.0, 2)
        summary = {
            'completed_count': len(completed_keys),
            'skipped_from_resume': total_skipped_resume,
            'unavailable_count': len(unavailable),
            'unavailable': unavailable,
            'records_upserted': total_upserted,
            'duration_ms': duration_ms,
        }
        self._record_health(
            'historical_backfill',
            status='OK' if not unavailable else 'DEGRADED',
            database_uri=database_uri,
            error_message=None if not unavailable else f'{len(unavailable)} symbol/timeframe pairs unavailable',
            metadata=summary,
            succeeded=(len(completed_keys) > 0),
        )
        return summary
