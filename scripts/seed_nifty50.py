"""Idempotent seed script for NSE sectors and Nifty 50 constituents."""
from datetime import datetime, timezone

from app.database import get_db_session, upsert_rows
from app.models.data_engineering import SectorMaster, StockMaster
from app.models.trading import NIFTY_50_DEFAULT
from app.models.nse_universe import NSE_2000_MAP

DEFAULT_SECTORS = [
    ('Banking & Finance', '^NSEBANK'),
    ('IT', '^CNXIT'),
    ('Auto', '^CNXAUTO'),
    ('Pharma', '^CNXPHARMA'),
    ('FMCG', '^CNXFMCG'),
    ('Metals', '^CNXMETAL'),
    ('Energy', '^CNXENERGY'),
    ('Infrastructure', '^CNXINFRA'),
    ('Telecom', None),
    ('Consumer', '^CNXCONSUM'),
    ('Other', '^NSEI'),
]

SECTOR_MAP = {
    'HDFCBANK.NS': 'Banking & Finance', 'ICICIBANK.NS': 'Banking & Finance', 'SBIN.NS': 'Banking & Finance',
    'KOTAKBANK.NS': 'Banking & Finance', 'AXISBANK.NS': 'Banking & Finance', 'INDUSINDBK.NS': 'Banking & Finance',
    'BAJFINANCE.NS': 'Banking & Finance', 'BAJAJFINSV.NS': 'Banking & Finance', 'HDFCLIFE.NS': 'Banking & Finance',
    'SBILIFE.NS': 'Banking & Finance', 'SHRIRAMFIN.NS': 'Banking & Finance', 'JIOFIN.NS': 'Banking & Finance',
    'TCS.NS': 'IT', 'INFY.NS': 'IT', 'HCLTECH.NS': 'IT', 'WIPRO.NS': 'IT', 'TECHM.NS': 'IT', 'LTIM.NS': 'IT',
    'MARUTI.NS': 'Auto', 'M&M.NS': 'Auto', 'TATAMOTORS.NS': 'Auto', 'BAJAJ-AUTO.NS': 'Auto',
    'HEROMOTOCO.NS': 'Auto', 'EICHERMOT.NS': 'Auto',
    'SUNPHARMA.NS': 'Pharma', 'DRREDDY.NS': 'Pharma', 'CIPLA.NS': 'Pharma', 'DIVISLAB.NS': 'Pharma',
    'APOLLOHOSP.NS': 'Pharma',
    'ITC.NS': 'FMCG', 'HINDUNILVR.NS': 'FMCG', 'NESTLEIND.NS': 'FMCG', 'BRITANNIA.NS': 'FMCG',
    'TATACONSUM.NS': 'FMCG',
    'TATASTEEL.NS': 'Metals', 'HINDALCO.NS': 'Metals', 'JSWSTEEL.NS': 'Metals', 'COALINDIA.NS': 'Metals',
    'RELIANCE.NS': 'Energy', 'ONGC.NS': 'Energy', 'BPCL.NS': 'Energy', 'NTPC.NS': 'Energy', 'POWERGRID.NS': 'Energy',
    'LT.NS': 'Infrastructure', 'ADANIENT.NS': 'Infrastructure', 'ADANIPORTS.NS': 'Infrastructure',
    'ULTRACEMCO.NS': 'Infrastructure', 'GRASIM.NS': 'Infrastructure',
    'BHARTIARTL.NS': 'Telecom',
    'TITAN.NS': 'Consumer', 'ASIANPAINT.NS': 'Consumer', 'TRENT.NS': 'Consumer', 'BEL.NS': 'Infrastructure',
}


def seed_nifty50(database_uri: str | None = None) -> dict:
    now = datetime.now(timezone.utc)
    with get_db_session(database_uri) as session:
        sector_rows = [
            {'sector_name': name, 'sector_symbol': sym, 'created_at': now}
            for name, sym in DEFAULT_SECTORS
        ]
        upsert_rows(session, SectorMaster, sector_rows, ['sector_name'], ['sector_symbol'])

        sectors = {s.sector_name: s.id for s in session.query(SectorMaster).all()}
        other_id = sectors['Other']

        stock_rows = []
        for sym in NIFTY_50_DEFAULT[:50]:
            meta = NSE_2000_MAP.get(sym, {})
            sector_name = SECTOR_MAP.get(sym, 'Other')
            stock_rows.append({
                'symbol': sym,
                'exchange': 'NSE',
                'company_name': meta.get('name', sym.replace('.NS', '')),
                'sector_id': sectors.get(sector_name, other_id),
                'is_active': True,
                'created_at': now,
                'updated_at': now,
            })

        upsert_rows(
            session,
            StockMaster,
            stock_rows,
            ['symbol'],
            ['exchange', 'company_name', 'sector_id', 'is_active', 'updated_at'],
        )
        return {'sectors': len(sector_rows), 'stocks': len(stock_rows)}


if __name__ == '__main__':
    print('Seeded:', seed_nifty50())
