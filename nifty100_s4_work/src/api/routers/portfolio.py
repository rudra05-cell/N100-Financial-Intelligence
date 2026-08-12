"""GET /api/v1/portfolio/stats"""
import os, sqlite3
from fastapi import APIRouter
DB = os.getenv("DB_PATH","data/nifty100.db")
router = APIRouter()

@router.get("/portfolio/stats")
def portfolio_stats():
    try:
        import pandas as pd
        conn = sqlite3.connect(DB)
        fr = pd.read_sql("""SELECT fr.* FROM financial_ratios fr
            INNER JOIN (SELECT company_id, MAX(year) mx FROM financial_ratios GROUP BY company_id)
            lyr ON fr.company_id=lyr.company_id AND fr.year=lyr.mx""", conn)
        conn.close()
        metrics = ["return_on_equity_pct","return_on_capital_pct","net_profit_margin_pct",
                   "debt_to_equity","revenue_cagr_5yr","pat_cagr_5yr",
                   "free_cash_flow_cr","asset_turnover","composite_quality_score"]
        result = {}
        for m in metrics:
            if m not in fr.columns: continue
            vals = pd.to_numeric(fr[m], errors="coerce").dropna()
            result[m] = {
                "P10": round(float(vals.quantile(0.10)),2),
                "P25": round(float(vals.quantile(0.25)),2),
                "P50": round(float(vals.quantile(0.50)),2),
                "P75": round(float(vals.quantile(0.75)),2),
                "P90": round(float(vals.quantile(0.90)),2),
                "mean": round(float(vals.mean()),2),
                "std":  round(float(vals.std()),2),
                "count": int(vals.count()),
            }
        return {"companies": 92, "metrics": result}
    except Exception as e:
        return {"error": str(e)}
