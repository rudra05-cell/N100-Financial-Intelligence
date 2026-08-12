"""GET /api/v1/peers/*"""
import os, sqlite3
from fastapi import APIRouter, HTTPException
DB = os.getenv("DB_PATH","data/nifty100.db")
router = APIRouter()

def _rows(sql, params=()):
    conn = sqlite3.connect(DB, check_same_thread=False); conn.row_factory = sqlite3.Row
    r = [dict(x) for x in conn.execute(sql, params).fetchall()]; conn.close(); return r

@router.get("/peers/{group_name}")
def peer_group(group_name: str):
    rows = _rows("SELECT DISTINCT peer_group_name FROM peer_percentiles WHERE peer_group_name=?", (group_name,))
    if not rows: raise HTTPException(404, f"Peer group '{group_name}' not found")
    data = _rows("""SELECT pp.company_id, c.company_name, pp.metric, pp.value, pp.percentile_rank
        FROM peer_percentiles pp JOIN companies c ON pp.company_id=c.id
        WHERE pp.peer_group_name=? ORDER BY pp.company_id, pp.metric""", (group_name,))
    return {"peer_group": group_name, "count": len(set(r["company_id"] for r in data)), "data": data}
