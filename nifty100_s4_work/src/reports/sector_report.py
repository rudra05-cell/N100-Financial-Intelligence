"""
src/reports/sector_report.py
Day 34 -- Sector Report PDF Generator. 11 PDFs, one per broad sector.
Usage: python src/reports/sector_report.py
"""
import logging, os, sqlite3, sys
from io import BytesIO
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np, pandas as pd

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (BaseDocTemplate, Frame, HRFlowable, Image,
    PageTemplate, Paragraph, Spacer, Table, TableStyle)

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"),
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s")
logger = logging.getLogger(__name__)

DB_PATH  = os.getenv("DB_PATH","data/nifty100.db")
OUT_DIR  = Path("reports/sector"); OUT_DIR.mkdir(parents=True, exist_ok=True)
PAGE_W, PAGE_H = A4; M = 1.5*cm; UW = PAGE_W - 2*M

NAVY  = colors.HexColor("#0D2137"); BLUE = colors.HexColor("#1565C0")
LBLUE = colors.HexColor("#E3F2FD"); GREY = colors.HexColor("#607D8B")
WHITE = colors.white

S_TTL = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=18, textColor=WHITE)
S_SUB = ParagraphStyle("s", fontName="Helvetica",      fontSize=9,  textColor=LBLUE)
S_H   = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=11, textColor=BLUE, spaceBefore=6, spaceAfter=4)
S_B   = ParagraphStyle("b", fontName="Helvetica",      fontSize=8,  textColor=colors.black, spaceAfter=2)
S_FT  = ParagraphStyle("f", fontName="Helvetica",      fontSize=6,  textColor=GREY, alignment=1)

H_FILL = TableStyle([("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#1565C0")),
    ("TEXTCOLOR",(0,0),(-1,-1),WHITE),("FONTNAME",(0,0),(-1,-1),"Helvetica-Bold"),
    ("FONTSIZE",(0,0),(-1,-1),8),("ALIGN",(0,0),(-1,-1),"CENTER"),
    ("VALIGN",(0,0),(-1,-1),"MIDDLE"),("TOPPADDING",(0,0),(-1,-1),4),
    ("BOTTOMPADDING",(0,0),(-1,-1),4)])

def _fmt(v, d=1, s=""):
    try: f=float(v); return "N/A" if np.isnan(f) else f"{f:.{d}f}{s}"
    except: return "N/A"

def _bar_chart(data, title, xlabel, w=14):
    fig,ax = plt.subplots(figsize=(w/2.54, 3.2))
    names  = [str(d[0])[:18] for d in data]
    vals   = [float(d[1]) if d[1] is not None else 0 for d in data]
    clrs   = ["#1565C0" if v>=0 else "#C62828" for v in vals]
    ax.barh(names, vals, color=clrs, alpha=0.85)
    ax.set_xlabel(xlabel, fontsize=7); ax.set_title(title, fontsize=9, fontweight="bold")
    ax.tick_params(axis="both", labelsize=6)
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    fig.tight_layout()
    buf = BytesIO(); fig.savefig(buf,format="png",dpi=120,bbox_inches="tight",facecolor="white")
    plt.close(fig); buf.seek(0); return buf

def generate_sector_report(sector_name, conn):
    cos = pd.read_sql(f"""
        SELECT fr.company_id, c.company_name, s.sub_sector,
               fr.return_on_equity_pct, fr.return_on_capital_pct,
               fr.net_profit_margin_pct, fr.debt_to_equity,
               fr.revenue_cagr_5yr, fr.pat_cagr_5yr,
               fr.free_cash_flow_cr, fr.composite_quality_score,
               fr.capital_allocation_pattern
        FROM financial_ratios fr
        INNER JOIN (SELECT company_id, MAX(year) mx FROM financial_ratios GROUP BY company_id)
        lyr ON fr.company_id=lyr.company_id AND fr.year=lyr.mx
        JOIN companies c ON fr.company_id=c.id
        JOIN sectors s ON fr.company_id=s.company_id
        WHERE s.broad_sector='{sector_name}'
        ORDER BY fr.composite_quality_score DESC
    """, conn)

    if cos.empty:
        logger.warning("No data for sector: %s", sector_name); return None

    out = OUT_DIR / f"{sector_name.replace(' ','_').replace('&','and')}_report.pdf"
    doc = BaseDocTemplate(str(out), pagesize=A4,
        leftMargin=M, rightMargin=M, topMargin=M, bottomMargin=M, title=f"{sector_name} Sector Report")
    doc.addPageTemplates([PageTemplate(id="main",frames=[Frame(M,M,UW,PAGE_H-2*M,id="main")])])

    els = []

    # Header
    hdr = Table([[Paragraph(f"<b>{sector_name}</b>", S_TTL),
                  Paragraph(f"{len(cos)} Companies . Nifty 100", S_SUB)]],
                colWidths=[UW*0.7, UW*0.3])
    hdr.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),NAVY),("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("LEFTPADDING",(0,0),(-1,-1),10),("TOPPADDING",(0,0),(-1,-1),10),("BOTTOMPADDING",(0,0),(-1,-1),10)]))
    els.append(hdr); els.append(Spacer(1,0.3*cm))

    # Sector median KPI tiles
    def med(col): return cos[col].pipe(pd.to_numeric, errors="coerce").median()
    kpi_data = [["Median ROE %","Median ROCE %","Median NPM %","Median D/E","Med Rev CAGR","Avg Score"],
                [_fmt(med("return_on_equity_pct"),1,"%"), _fmt(med("return_on_capital_pct"),1,"%"),
                 _fmt(med("net_profit_margin_pct"),1,"%"), _fmt(med("debt_to_equity"),2,"x"),
                 _fmt(med("revenue_cagr_5yr"),1,"%"), _fmt(med("composite_quality_score"),1)]]
    kt = Table(kpi_data, colWidths=[UW/6]*6, rowHeights=[0.8*cm, 1.2*cm])
    kt.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),BLUE),("TEXTCOLOR",(0,0),(-1,0),WHITE),
        ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),8),
        ("ALIGN",(0,0),(-1,-1),"CENTER"),("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("BACKGROUND",(0,1),(-1,-1),LBLUE),("FONTNAME",(0,1),(-1,-1),"Helvetica-Bold"),
        ("FONTSIZE",(0,1),(-1,-1),12),("TEXTCOLOR",(0,1),(-1,-1),BLUE),
        ("GRID",(0,0),(-1,-1),0.3,WHITE)]))
    els.append(kt); els.append(Spacer(1,0.3*cm))

    # Bar chart -- ROE by company
    roe_data = [(row["company_id"], pd.to_numeric(row["return_on_equity_pct"],errors="coerce"))
                for _,row in cos.iterrows()]
    roe_data.sort(key=lambda x: x[1] if x[1]==x[1] else -999)
    buf = _bar_chart(roe_data, f"{sector_name} -- ROE % by Company", "ROE %", w=UW*2.54)
    chart_h = min(max(3.5, len(cos)*0.35), 8.0)
    els.append(Image(buf, width=UW, height=chart_h*cm)); els.append(Spacer(1,0.3*cm))

    # Company table
    els.append(Paragraph("Company Rankings", S_H))
    cols = ["company_id","company_name","return_on_equity_pct","net_profit_margin_pct",
            "debt_to_equity","revenue_cagr_5yr","pat_cagr_5yr","free_cash_flow_cr",
            "composite_quality_score","capital_allocation_pattern"]
    hdrs = ["Ticker","Company","ROE%","NPM%","D/E","RevCAGR5","PATCAGR5","FCF(Cr)","Score","Pattern"]
    widths = [1.5*cm,3.5*cm,1.3*cm,1.3*cm,1.2*cm,1.5*cm,1.5*cm,1.8*cm,1.2*cm,2.2*cm]

    tbl_data = [hdrs]
    for _,row in cos.iterrows():
        tbl_data.append([
            str(row.get("company_id","")),
            str(row.get("company_name",""))[:22],
            _fmt(row.get("return_on_equity_pct"),1,"%"),
            _fmt(row.get("net_profit_margin_pct"),1,"%"),
            _fmt(row.get("debt_to_equity"),2,"x"),
            _fmt(row.get("revenue_cagr_5yr"),1,"%"),
            _fmt(row.get("pat_cagr_5yr"),1,"%"),
            _fmt(row.get("free_cash_flow_cr"),0),
            _fmt(row.get("composite_quality_score"),1),
            str(row.get("capital_allocation_pattern",""))[:16],
        ])

    tbl = Table(tbl_data, colWidths=widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#1565C0")),
        ("TEXTCOLOR",(0,0),(-1,0),WHITE),("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),
        ("FONTSIZE",(0,0),(-1,-1),7),("ALIGN",(0,0),(-1,-1),"CENTER"),
        ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.HexColor("#F8F9FA"), WHITE]),
        ("GRID",(0,0),(-1,-1),0.3,colors.HexColor("#CFD8DC")),
        ("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),3),
        ("WORDWRAP",(0,0),(-1,-1),True),
    ]))
    els.append(tbl)
    els.append(Spacer(1,0.2*cm))
    els.append(HRFlowable(width=UW, thickness=0.5, color=GREY))
    els.append(Paragraph("Nifty 100 Financial Intelligence Platform . v1.0 . All values in INR Crore", S_FT))

    doc.build(els)
    logger.info("Sector report: %s (%d companies) -> %s", sector_name, len(cos), out.name)
    return out


def run_all_sector_reports():
    conn = sqlite3.connect(DB_PATH)
    sectors = [r[0] for r in conn.execute("SELECT DISTINCT broad_sector FROM sectors ORDER BY broad_sector").fetchall()]
    generated = 0
    for s in sectors:
        r = generate_sector_report(s, conn)
        if r: generated += 1
    conn.close()
    logger.info("Sector reports generated: %d/%d", generated, len(sectors))
    return generated


if __name__ == "__main__":
    run_all_sector_reports()
