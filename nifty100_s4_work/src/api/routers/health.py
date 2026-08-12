"""GET /api/v1/health"""
import sqlite3, time, os
from fastapi import APIRouter
DB = os.getenv("DB_PATH","data/nifty100.db")
router = APIRouter()
_start = time.time()

@router.get("/health")
def health():
    conn = sqlite3.connect(DB)
    tables = ["companies","profitandloss","balancesheet","cashflow","financial_ratios",
              "sectors","stock_prices","documents","market_cap","peer_percentiles"]
    counts = {}
    for t in tables:
        try: counts[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        except: counts[t] = 0
    conn.close()
    return {"status":"ok","db_row_counts":counts,"uptime_seconds":round(time.time()-_start,1),"version":"1.0.0"}
