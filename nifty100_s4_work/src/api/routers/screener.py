"""GET /api/v1/screener"""
import os, sqlite3
from fastapi import APIRouter, HTTPException, Query
from typing import Optional

DB = os.getenv("DB_PATH","data/nifty100.db")
router = APIRouter()

@router.get("/screener")
def screener(
    min_roe:          Optional[float] = None,
    max_de:           Optional[float] = None,
    min_fcf:          Optional[float] = None,
    sector:           Optional[str]   = None,
    min_rev_cagr_5yr: Optional[float] = None,
    min_pat_cagr_5yr: Optional[float] = None,
    max_pe:           Optional[float] = None,
    min_score:        Optional[float] = None,
):
    try:
        conn = sqlite3.connect(DB, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        sql = """
            SELECT fr.company_id, c.company_name, s.broad_sector,
                   fr.return_on_equity_pct, fr.return_on_capital_pct,
                   fr.net_profit_margin_pct, fr.debt_to_equity,
                   fr.free_cash_flow_cr, fr.revenue_cagr_5yr,
                   fr.pat_cagr_5yr, fr.composite_quality_score,
                   mc.pe_ratio, mc.dividend_yield_pct
            FROM financial_ratios fr
            INNER JOIN (SELECT company_id, MAX(year) mx FROM financial_ratios GROUP BY company_id)
            lyr ON fr.company_id=lyr.company_id AND fr.year=lyr.mx
            LEFT JOIN companies c ON fr.company_id=c.id
            LEFT JOIN sectors s ON fr.company_id=s.company_id
            LEFT JOIN (SELECT mc2.* FROM market_cap mc2
                INNER JOIN (SELECT company_id, MAX(year) mx FROM market_cap GROUP BY company_id)
                lmc ON mc2.company_id=lmc.company_id AND mc2.year=lmc.mx) mc
                ON fr.company_id=mc.company_id
            WHERE 1=1
        """
        params = []
        if min_roe is not None:          sql += " AND fr.return_on_equity_pct >= ?";   params.append(min_roe)
        if max_de  is not None:          sql += " AND (fr.debt_to_equity <= ? OR s.broad_sector='Financials')"; params.append(max_de)
        if min_fcf is not None:          sql += " AND fr.free_cash_flow_cr >= ?";       params.append(min_fcf)
        if sector:                       sql += " AND s.broad_sector = ?";              params.append(sector)
        if min_rev_cagr_5yr is not None: sql += " AND fr.revenue_cagr_5yr >= ?";       params.append(min_rev_cagr_5yr)
        if min_pat_cagr_5yr is not None: sql += " AND fr.pat_cagr_5yr >= ?";           params.append(min_pat_cagr_5yr)
        if max_pe  is not None:          sql += " AND (mc.pe_ratio <= ? OR mc.pe_ratio IS NULL)"; params.append(max_pe)
        if min_score is not None:        sql += " AND fr.composite_quality_score >= ?"; params.append(min_score)

        sql += " ORDER BY fr.composite_quality_score DESC"
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
        conn.close()
        return {"count": len(rows), "results": rows}
    except Exception as e:
        raise HTTPException(400, str(e))
