"""GET /api/v1/sectors/*"""
import os, sqlite3
from fastapi import APIRouter, HTTPException
DB = os.getenv("DB_PATH","data/nifty100.db")
router = APIRouter()

def _rows(sql, params=()):
    conn = sqlite3.connect(DB, check_same_thread=False); conn.row_factory = sqlite3.Row
    r = [dict(x) for x in conn.execute(sql, params).fetchall()]; conn.close(); return r

@router.get("/sectors")
def list_sectors():
    return _rows("""SELECT s.broad_sector, COUNT(DISTINCT s.company_id) company_count,
        ROUND(AVG(fr.return_on_equity_pct),1) median_roe,
        ROUND(AVG(fr.net_profit_margin_pct),1) median_npm,
        ROUND(AVG(fr.debt_to_equity),2) median_de,
        ROUND(AVG(mc.pe_ratio),1) median_pe
        FROM sectors s
        LEFT JOIN (SELECT fr2.* FROM financial_ratios fr2
            INNER JOIN (SELECT company_id, MAX(year) mx FROM financial_ratios GROUP BY company_id)
            lyr ON fr2.company_id=lyr.company_id AND fr2.year=lyr.mx) fr
            ON s.company_id=fr.company_id
        LEFT JOIN (SELECT mc2.* FROM market_cap mc2
            INNER JOIN (SELECT company_id,MAX(year) mx FROM market_cap GROUP BY company_id)
            lmc ON mc2.company_id=lmc.company_id AND mc2.year=lmc.mx) mc
            ON s.company_id=mc.company_id
        GROUP BY s.broad_sector ORDER BY company_count DESC""")

@router.get("/sectors/{sector}/companies")
def sector_companies(sector: str):
    rows = _rows("""SELECT fr.company_id, c.company_name, s.sub_sector,
        fr.return_on_equity_pct, fr.net_profit_margin_pct, fr.debt_to_equity,
        fr.revenue_cagr_5yr, fr.free_cash_flow_cr, fr.composite_quality_score
        FROM financial_ratios fr
        INNER JOIN (SELECT company_id,MAX(year) mx FROM financial_ratios GROUP BY company_id)
        lyr ON fr.company_id=lyr.company_id AND fr.year=lyr.mx
        JOIN companies c ON fr.company_id=c.id
        JOIN sectors s ON fr.company_id=s.company_id
        WHERE s.broad_sector=? ORDER BY fr.composite_quality_score DESC""", (sector,))
    if not rows: raise HTTPException(404, f"Sector '{sector}' not found or has no data")
    return {"sector": sector, "count": len(rows), "companies": rows}
