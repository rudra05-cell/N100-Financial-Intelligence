"""GET /api/v1/companies/* -- 6 endpoints"""
import os, sqlite3
from pathlib import Path
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

DB = os.getenv("DB_PATH","data/nifty100.db")
router = APIRouter()

def _conn():
    c = sqlite3.connect(DB, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c

def _rows(sql, params=()):
    with _conn() as c:
        return [dict(r) for r in c.execute(sql, params).fetchall()]

@router.get("/companies")
def list_companies(sector: str=None, market_cap_category: str=None, search: str=None):
    sql = """SELECT c.id, c.company_name, s.broad_sector, s.sub_sector, s.market_cap_category,
                    c.roe_percentage, c.roce_percentage
             FROM companies c LEFT JOIN sectors s ON c.id=s.company_id WHERE 1=1"""
    params = []
    if sector:               sql += " AND s.broad_sector=?";  params.append(sector)
    if market_cap_category:  sql += " AND s.market_cap_category=?"; params.append(market_cap_category)
    if search:               sql += " AND (c.id LIKE ? OR c.company_name LIKE ?)"; params += [f"%{search}%"]*2
    return _rows(sql + " ORDER BY c.company_name", params)

@router.get("/companies/{ticker}")
def get_company(ticker: str):
    ticker = ticker.upper()
    rows = _rows("""SELECT c.*, s.broad_sector, s.sub_sector, s.index_weight_pct
        FROM companies c LEFT JOIN sectors s ON c.id=s.company_id WHERE c.id=?""", (ticker,))
    if not rows: raise HTTPException(404, f"Ticker '{ticker}' not found")
    co = rows[0]
    # Add latest KPIs
    kpi = _rows("""SELECT * FROM financial_ratios WHERE company_id=?
        ORDER BY year DESC LIMIT 1""", (ticker,))
    if kpi: co["latest_kpis"] = kpi[0]
    return co

@router.get("/companies/{ticker}/pl")
def get_pl(ticker: str, from_year: str=None, to_year: str=None):
    ticker = ticker.upper()
    if not _rows("SELECT 1 FROM companies WHERE id=?", (ticker,)):
        raise HTTPException(404, f"Ticker '{ticker}' not found")
    sql = "SELECT * FROM profitandloss WHERE company_id=?"
    params = [ticker]
    if from_year: sql += " AND year>=?"; params.append(from_year)
    if to_year:   sql += " AND year<=?"; params.append(to_year)
    return _rows(sql + " ORDER BY year", params)

@router.get("/companies/{ticker}/bs")
def get_bs(ticker: str, from_year: str=None, to_year: str=None):
    ticker = ticker.upper()
    if not _rows("SELECT 1 FROM companies WHERE id=?", (ticker,)):
        raise HTTPException(404, f"Ticker '{ticker}' not found")
    sql = "SELECT * FROM balancesheet WHERE company_id=?"
    params = [ticker]
    if from_year: sql += " AND year>=?"; params.append(from_year)
    if to_year:   sql += " AND year<=?"; params.append(to_year)
    return _rows(sql + " ORDER BY year", params)

@router.get("/companies/{ticker}/cashflow")
def get_cashflow(ticker: str, from_year: str=None, to_year: str=None):
    ticker = ticker.upper()
    if not _rows("SELECT 1 FROM companies WHERE id=?", (ticker,)):
        raise HTTPException(404, f"Ticker '{ticker}' not found")
    sql = "SELECT * FROM cashflow WHERE company_id=?"
    params = [ticker]
    if from_year: sql += " AND year>=?"; params.append(from_year)
    if to_year:   sql += " AND year<=?"; params.append(to_year)
    return _rows(sql + " ORDER BY year", params)

@router.get("/companies/{ticker}/ratios")
def get_ratios(ticker: str, year: str=None):
    ticker = ticker.upper()
    if not _rows("SELECT 1 FROM companies WHERE id=?", (ticker,)):
        raise HTTPException(404, f"Ticker '{ticker}' not found")
    sql = "SELECT * FROM financial_ratios WHERE company_id=?"
    params = [ticker]
    if year: sql += " AND year=?"; params.append(year)
    return _rows(sql + " ORDER BY year", params)

@router.get("/companies/{ticker}/tearsheet")
def get_tearsheet(ticker: str):
    ticker = ticker.upper()
    path   = Path(f"reports/tearsheets/{ticker}_tearsheet.pdf")
    if not path.exists():
        raise HTTPException(404, f"Tearsheet for '{ticker}' not found. Run make report to generate.")
    return FileResponse(str(path), media_type="application/pdf",
                        filename=f"{ticker}_tearsheet.pdf")

@router.get("/companies/{ticker}/peers/compare")
def peer_compare(ticker: str, year: str=None):
    ticker = ticker.upper()
    if not _rows("SELECT 1 FROM companies WHERE id=?", (ticker,)):
        raise HTTPException(404, f"Ticker '{ticker}' not found")
    pctls = _rows("""SELECT pp.metric, pp.value AS company_value, pp.percentile_rank,
        pp.peer_group_name
        FROM peer_percentiles pp WHERE pp.company_id=?""", (ticker,))
    if not pctls:
        return {"company_id": ticker, "message": "No peer group assigned", "data": []}
    return {"company_id": ticker, "peer_data": pctls}
