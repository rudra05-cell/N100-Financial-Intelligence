"""GET /api/v1/market-cap/*"""
import os, sqlite3
from fastapi import APIRouter, HTTPException
DB = os.getenv("DB_PATH","data/nifty100.db")
router = APIRouter()

def _rows(sql, params=()):
    conn = sqlite3.connect(DB, check_same_thread=False); conn.row_factory = sqlite3.Row
    r = [dict(x) for x in conn.execute(sql, params).fetchall()]; conn.close(); return r

@router.get("/market-cap/{ticker}")
def market_cap(ticker: str, from_year: int=None, to_year: int=None):
    ticker = ticker.upper()
    if not _rows("SELECT 1 FROM companies WHERE id=?", (ticker,)):
        raise HTTPException(404, f"Ticker '{ticker}' not found")
    sql = "SELECT year, market_cap_crore, enterprise_value_crore, pe_ratio, pb_ratio, ev_ebitda, dividend_yield_pct FROM market_cap WHERE company_id=?"
    params = [ticker]
    if from_year: sql += " AND year>=?"; params.append(from_year)
    if to_year:   sql += " AND year<=?"; params.append(to_year)
    return _rows(sql + " ORDER BY year", params)
