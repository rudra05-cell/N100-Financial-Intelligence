"""
src/analytics/cashflow_intelligence.py
Day 31-32 -- Cash Flow Intelligence Module.
Usage: python src/analytics/cashflow_intelligence.py
"""

import logging, os, sqlite3, sys
from pathlib import Path
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"),
                    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s")
logger = logging.getLogger(__name__)

DB_PATH    = os.getenv("DB_PATH",    "data/nifty100.db")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "output")
Path(OUTPUT_DIR).mkdir(exist_ok=True)

H_FILL = PatternFill("solid", fgColor="1565C0")
H_FONT = Font(bold=True, color="FFFFFF", size=10)
G_FILL = PatternFill("solid", fgColor="C8E6C9")
A_FILL = PatternFill("solid", fgColor="FFF9C4")
R_FILL = PatternFill("solid", fgColor="FFCDD2")
B_FILL = PatternFill("solid", fgColor="E3F2FD")
THIN   = Border(left=Side(style="thin"),right=Side(style="thin"),
                top=Side(style="thin"), bottom=Side(style="thin"))


def _n(v):
    try: r=float(v); return None if np.isnan(r) else r
    except: return None


def _cagr(vals, n):
    clean = [v for v in vals if v is not None]
    if len(clean) <= n: return None
    s,e = clean[-(n+1)], clean[-1]
    if s<=0 or e<0: return None
    return round(((e/s)**(1/n)-1)*100, 2)


def run_cashflow_intelligence():
    conn = sqlite3.connect(DB_PATH)
    cf   = pd.read_sql("SELECT * FROM cashflow  ORDER BY company_id,year", conn)
    pl   = pd.read_sql("SELECT company_id,year,sales,net_profit,operating_profit FROM profitandloss ORDER BY company_id,year", conn)
    bs   = pd.read_sql("SELECT company_id,year,borrowings FROM balancesheet ORDER BY company_id,year", conn)
    cos  = pd.read_sql("SELECT id company_id,company_name FROM companies", conn)
    sec  = pd.read_sql("SELECT company_id,broad_sector FROM sectors", conn)
    ca   = pd.read_sql("SELECT company_id,year,pattern_label FROM capital_allocation ORDER BY company_id,year", conn)

    records, distress, pat_changes = [], [], []

    for cid in cos["company_id"].tolist():
        c  = cf[cf["company_id"]==cid].sort_values("year").reset_index(drop=True)
        p  = pl[pl["company_id"]==cid].sort_values("year").reset_index(drop=True)
        b  = bs[bs["company_id"]==cid].sort_values("year").reset_index(drop=True)
        ca_c = ca[ca["company_id"]==cid].sort_values("year").reset_index(drop=True)
        if c.empty: continue

        cfo_v = pd.to_numeric(c["operating_activity"], errors="coerce").tolist()
        cfi_v = pd.to_numeric(c["investing_activity"], errors="coerce").tolist()
        cff_v = pd.to_numeric(c["financing_activity"], errors="coerce").tolist()
        np_v  = pd.to_numeric(p["net_profit"],  errors="coerce").tolist() if not p.empty else []
        sal_v = pd.to_numeric(p["sales"],        errors="coerce").tolist() if not p.empty else []
        bor_v = pd.to_numeric(b["borrowings"],   errors="coerce").tolist() if not b.empty else []
        op_v  = pd.to_numeric(p["operating_profit"], errors="coerce").tolist() if not p.empty else []

        # CFO quality
        pairs = [(c,n) for c,n in zip(cfo_v[-5:], np_v[-5:]) if n and n!=0 and c is not None and not np.isnan(c) and not np.isnan(n)]
        cfo_ratio = round(sum(c/n for c,n in pairs)/len(pairs),4) if pairs else None
        cfo_lbl   = ("High Quality Earnings" if cfo_ratio and cfo_ratio>1.0 else
                     "Moderate" if cfo_ratio and cfo_ratio>=0.5 else
                     "Accrual Risk" if cfo_ratio else "Insufficient Data")

        # CapEx intensity
        cfi_lt  = _n(c["investing_activity"].iloc[-1])
        sal_lt  = _n(p["sales"].iloc[-1]) if not p.empty else None
        capex_p = round(abs(cfi_lt)/sal_lt*100,2) if sal_lt and sal_lt!=0 and cfi_lt else None
        capex_l = ("Asset Light" if capex_p and capex_p<3 else
                   "Moderate"   if capex_p and capex_p<=8 else
                   "Capital Intensive" if capex_p else "Unknown")

        # FCF series + CAGR
        fcf_s = [(_n(a) or 0)+(_n(b_) or 0) for a,b_ in zip(cfo_v, cfi_v)]
        fcf_cagr = _cagr(fcf_s, 5)

        # FCF conversion
        fcf_lt = (_n(c["operating_activity"].iloc[-1]) or 0) + (cfi_lt or 0)
        op_lt  = _n(p["operating_profit"].iloc[-1]) if not p.empty else None
        fcf_conv = round(fcf_lt/op_lt*100,2) if op_lt and op_lt!=0 else None

        # Distress & deleveraging
        cfo_lt = _n(c["operating_activity"].iloc[-1])
        cff_lt = _n(c["financing_activity"].iloc[-1])
        distress_f  = bool(cfo_lt and cfo_lt<0 and cff_lt and cff_lt>0)
        delev_f     = bool(cff_lt and cff_lt<0 and len(bor_v)>=2 and
                           _n(bor_v[-1]) is not None and _n(bor_v[-2]) is not None and
                           _n(bor_v[-1]) < _n(bor_v[-2]))

        cap_lbl = ca_c["pattern_label"].iloc[-1] if not ca_c.empty else "Unknown"

        # Pattern changes
        for i in range(1, len(ca_c)):
            if ca_c.iloc[i-1]["pattern_label"] != ca_c.iloc[i]["pattern_label"]:
                pat_changes.append({"company_id":cid,"year":ca_c.iloc[i]["year"],
                    "from_pattern":ca_c.iloc[i-1]["pattern_label"],
                    "to_pattern":ca_c.iloc[i]["pattern_label"]})

        sector = sec[sec["company_id"]==cid]["broad_sector"].values
        sector = sector[0] if len(sector)>0 else ""
        name   = cos[cos["company_id"]==cid]["company_name"].values[0] if len(cos[cos["company_id"]==cid])>0 else cid

        records.append({"company_id":cid,"company_name":name,"sector":sector,
            "cfo_quality_score":cfo_ratio,"cfo_quality_label":cfo_lbl,
            "capex_intensity_pct":capex_p,"capex_label":capex_l,
            "fcf_cagr_5yr":fcf_cagr,"fcf_conversion_pct":fcf_conv,
            "distress_flag":distress_f,"deleveraging_flag":delev_f,
            "capital_allocation_label":cap_lbl})

        if distress_f:
            np_lt = _n(p["net_profit"].iloc[-1]) if not p.empty else None
            distress.append({"company_id":cid,"sector":sector,"cfo_value_cr":cfo_lt,
                             "cff_value_cr":cff_lt,"net_profit_cr":np_lt,"year":c["year"].iloc[-1]})

    df = pd.DataFrame(records)
    _export_xlsx(df, f"{OUTPUT_DIR}/cashflow_intelligence.xlsx")
    pd.DataFrame(distress).to_csv(f"{OUTPUT_DIR}/distress_alerts.csv", index=False)
    pd.DataFrame(pat_changes).to_csv(f"{OUTPUT_DIR}/pattern_changes.csv", index=False)
    logger.info("cashflow_intelligence.xlsx: %d rows | distress: %d | pattern changes: %d",
                len(df), len(distress), len(pat_changes))

    dist = df["capital_allocation_label"].value_counts()
    logger.info("Capital Allocation Distribution:\n%s", dist.to_string())
    conn.close()
    return df


def _export_xlsx(df, path):
    wb = Workbook(); ws = wb.active; ws.title = "Cash Flow Intelligence"
    ws.merge_cells(start_row=1,start_column=1,end_row=1,end_column=len(df.columns))
    tc = ws.cell(row=1,column=1,value="Nifty 100 -- Cash Flow Intelligence Report")
    tc.font = Font(bold=True,size=13,color="1565C0")
    tc.alignment = Alignment(horizontal="center")

    labels = {"company_id":"Ticker","company_name":"Company","sector":"Sector",
              "cfo_quality_score":"CFO/PAT Ratio","cfo_quality_label":"CFO Quality",
              "capex_intensity_pct":"CapEx %","capex_label":"CapEx Label",
              "fcf_cagr_5yr":"FCF CAGR 5yr%","fcf_conversion_pct":"FCF Conv%",
              "distress_flag":"Distress","deleveraging_flag":"Deleveraging",
              "capital_allocation_label":"Cap Pattern"}

    for ci,col in enumerate(df.columns,1):
        cell=ws.cell(row=2,column=ci,value=labels.get(col,col))
        cell.fill=H_FILL; cell.font=H_FONT
        cell.alignment=Alignment(horizontal="center",wrap_text=True)
        cell.border=THIN

    for ri,(_, row) in enumerate(df.iterrows(),3):
        for ci,col in enumerate(df.columns,1):
            val=row[col]
            disp=f"{val:.4f}" if isinstance(val,float) and not np.isnan(val) else ("Yes" if val is True else "No" if val is False else str(val) if val else "--")
            cell=ws.cell(row=ri,column=ci,value=disp)
            cell.alignment=Alignment(horizontal="center"); cell.border=THIN
            if col=="cfo_quality_label":
                cell.fill=G_FILL if val=="High Quality Earnings" else A_FILL if val=="Moderate" else R_FILL
            elif col=="distress_flag":
                cell.fill=R_FILL if val else G_FILL
            elif col=="deleveraging_flag":
                cell.fill=G_FILL if val else B_FILL
            elif col=="capex_label":
                cell.fill=G_FILL if val=="Asset Light" else A_FILL if val=="Moderate" else R_FILL

    for ci,col in enumerate(df.columns,1):
        ws.column_dimensions[get_column_letter(ci)].width=max(12,min(24,len(labels.get(col,col))+3))
    ws.freeze_panes="C3"
    wb.save(path)


if __name__ == "__main__":
    run_cashflow_intelligence()
