"""GET /api/v1/companies/{ticker}/documents"""
import os, sqlite3
from fastapi import APIRouter, HTTPException
DB = os.getenv("DB_PATH","data/nifty100.db")
router = APIRouter()

def _rows(sql, params=()):
    conn = sqlite3.connect(DB, check_same_thread=False); conn.row_factory = sqlite3.Row
    r = [dict(x) for x in conn.execute(sql, params).fetchall()]; conn.close(); return r

@router.get("/companies/{ticker}/documents")
def get_documents(ticker: str, from_year: int=None, to_year: int=None):
    ticker = ticker.upper()
    if not _rows("SELECT 1 FROM companies WHERE id=?", (ticker,)):
        raise HTTPException(404, f"Ticker '{ticker}' not found")
    sql = "SELECT Year, Annual_Report FROM documents WHERE company_id=?"
    params = [ticker]
    if from_year: sql += " AND Year>=?"; params.append(from_year)
    if to_year:   sql += " AND Year<=?"; params.append(to_year)
    rows = _rows(sql + " ORDER BY Year DESC", params)
    for r in rows:
        url = r.get("Annual_Report","")
        r["is_url_valid"] = bool(url and str(url) not in ("nan","None",""))
    return {"company_id": ticker, "count": len(rows), "documents": rows}
