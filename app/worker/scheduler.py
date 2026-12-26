"""
Persistent APScheduler worker for Railway Service B (single replica).
Uses Asia/Kolkata timezone for NSE session scheduling and UTC for DB timestamps.

Start command:
    python -m app.worker.scheduler
"""
import logging
import signal
import sys

try:
    from dotenv import load_dotenv
    load_dotenv('.env')
except Exception:
    pass

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from app.ingestion.service import IngestionService

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s [%(name)s] %(message)s',
)
logger = logging.getLogger('ingestion_worker')


def build_scheduler(service: IngestionService | None = None) -> BlockingScheduler:
    svc = service or IngestionService()
    scheduler = BlockingScheduler(timezone='Asia/Kolkata')

    # Single controlled 5-minute intraday job (Mon-Fri 09:15-15:30 IST)
    scheduler.add_job(
        svc.run_ingestion_cycle,
        trigger=CronTrigger(day_of_week='mon-fri', hour='9-15', minute='*/5', timezone='Asia/Kolkata'),
        kwargs={'timeframes': ('5m',)},
        id='nse_5m_ingest',
        name='NSE Nifty 50 5-Minute Ingestion',
        max_instances=1,
        coalesce=True,
        misfire_grace_time=120,
        replace_existing=True,
    )

    # Post-close final daily/1h/15m reconciliation at 15:40 IST
    scheduler.add_job(
        svc.run_ingestion_cycle,
        trigger=CronTrigger(day_of_week='mon-fri', hour='15', minute='40', timezone='Asia/Kolkata'),
        kwargs={'timeframes': ('15m', '1h', '1d'), 'force': True},
        id='nse_eod_reconcile',
        name='NSE Post-Close Reconciliation',
        max_instances=1,
        coalesce=True,
        misfire_grace_time=600,
        replace_existing=True,
    )
    return scheduler


def main() -> None:
    scheduler = build_scheduler()

    def _shutdown(signum, frame):
        logger.info('Received signal %s; shutting down scheduler cleanly.', signum)
        scheduler.shutdown(wait=False)
        sys.exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    logger.info('Starting single-replica NSE ingestion worker (APScheduler, Asia/Kolkata).')
    scheduler.start()


if __name__ == '__main__':
    main()
