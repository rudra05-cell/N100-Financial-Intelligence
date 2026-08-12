"""
src/reports/portfolio_report.py
Day 35 -- Portfolio Summary PDF. One page per company, alphabetical by ticker.
Includes trend arrows ([UP] [DOWN] ->) based on YoY metric change.
Usage: python src/reports/portfolio_report.py
"""
import logging, os, sqlite3, sys
from pathlib import Path
import numpy as np, pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (BaseDocTemplate, Frame, NextPageTemplate, PageBreak,
    PageTemplate, Paragraph, Spacer, Table, TableStyle)

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"),
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s")
logger = logging.getLogger(__name__)

DB_PATH = os.getenv("DB_PATH","data/nifty100.db")
OUT_DIR = Path("reports/portfolio"); OUT_DIR.mkdir(parents=True, exist_ok=True)

NAVY=colors.HexColor("#0D2137"); BLUE=colors.HexColor("#1565C0")
LBLUE=colors.HexColor("#E3F2FD"); GREY=colors.HexColor("#607D8B")
GREEN=colors.HexColor("#2E7D32"); RED=colors.HexColor("#C62828")
WHITE=colors.white; PAGE_W,PAGE_H=A4; M=1.5*cm; UW=PAGE_W-2*M

S = {
    "h": ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=14, textColor=WHITE),
    "s": ParagraphStyle("s", fontName="Helvetica",      fontSize=9,  textColor=LBLUE),
    "b": ParagraphStyle("b", fontName="Helvetica",      fontSize=8,  textColor=colors.black),
    "f": ParagraphStyle("f", fontName="Helvetica",      fontSize=6,  textColor=GREY, alignment=1),
}

def _fmt(v, d=1, sfx=""):
    try: f=float(v); return "N/A" if np.isnan(f) else f"{f:.{d}f}{sfx}"
    except: return "N/A"

def _arrow(curr, prev):
    try:
        c,p = float(curr), float(prev)
        if abs(c-p)/max(abs(p),1)*100 <= 2: return "->"
        return "[UP]" if c>p else "[DOWN]"
    except: return "->"

def _arrow_color(arrow):
    return GREEN if arrow=="[UP]" else RED if arrow=="[DOWN]" else GREY

def build_portfolio_pdf():
    conn = sqlite3.connect(DB_PATH)
    fr   = pd.read_sql("SELECT * FROM financial_ratios ORDER BY company_id, year", conn)
    cos  = pd.read_sql("SELECT id company_id, company_name FROM companies ORDER BY id", conn)
    sec  = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)
    conn.close()

    out = OUT_DIR / "portfolio_summary.pdf"
    doc = BaseDocTemplate(str(out), pagesize=A4,
        leftMargin=M, rightMargin=M, topMargin=M, bottomMargin=M,
        title="Nifty 100 Portfolio Summary")
    doc.addPageTemplates([PageTemplate(id="main",frames=[Frame(M,M,UW,PAGE_H-2*M,id="main")])])

    all_els = []
    metrics = [
        ("return_on_equity_pct",  "ROE %",        1, "%"),
        ("net_profit_margin_pct", "NPM %",         1, "%"),
        ("debt_to_equity",        "D/E x",         2, "x"),
        ("revenue_cagr_5yr",      "Rev CAGR 5yr",  1, "%"),
        ("free_cash_flow_cr",     "FCF (INRCr)",     0, ""),
        ("composite_quality_score","Score",         1, ""),
    ]

    for _, co_row in cos.iterrows():
        cid    = co_row["company_id"]
        name   = co_row["company_name"]
        sector = sec[sec["company_id"]==cid]["broad_sector"].values
        sector = sector[0] if len(sector)>0 else ""

        fr_co  = fr[fr["company_id"]==cid].sort_values("year").reset_index(drop=True)
        if fr_co.empty:
            continue

        latest = fr_co.iloc[-1]
        prev   = fr_co.iloc[-2] if len(fr_co)>=2 else latest

        # Header
        hdr = Table([[Paragraph(f"<b>{name}</b>", S["h"]),
                      Paragraph(f"{cid} . {sector}", S["s"])]],
                    colWidths=[UW*0.7, UW*0.3])
        hdr.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),NAVY),
            ("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LEFTPADDING",(0,0),(-1,-1),10),
            ("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8)]))
        all_els.append(hdr); all_els.append(Spacer(1,0.3*cm))

        # 6 KPI tiles with trend arrows
        tile_row = []
        for col, lbl, d, sfx in metrics:
            curr_v = latest.get(col)
            prev_v = prev.get(col)
            arrow  = _arrow(curr_v, prev_v)
            val    = _fmt(curr_v, d, sfx)
            ac     = _arrow_color(arrow)
            tile_row.append([
                Paragraph(lbl, ParagraphStyle("kl", fontName="Helvetica-Bold", fontSize=7,
                                              textColor=GREY, alignment=1)),
                Paragraph(f"{val}", ParagraphStyle("kv", fontName="Helvetica-Bold", fontSize=13,
                                                   textColor=BLUE, alignment=1)),
                Paragraph(arrow, ParagraphStyle("ka", fontName="Helvetica-Bold", fontSize=12,
                                                textColor=ac, alignment=1)),
            ])

        # Display as 3 columns x 2 rows (flattened)
        row1 = [tile_row[0], tile_row[1], tile_row[2]]
        row2 = [tile_row[3], tile_row[4], tile_row[5]]

        for row in [row1, row2]:
            cells = []
            for cell in row:
                cells.append(cell)
            # Each cell is 3 paragraphs -- wrap in nested table
            nested = []
            for cell in row:
                nt = Table([[cell[0]],[cell[1]],[cell[2]]], colWidths=[UW/3-0.2*cm])
                nt.setStyle(TableStyle([("ALIGN",(0,0),(-1,-1),"CENTER"),
                    ("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),3)]))
                nested.append(nt)
            outer = Table([nested], colWidths=[UW/3]*3)
            outer.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),LBLUE),
                ("GRID",(0,0),(-1,-1),0.3,WHITE),("VALIGN",(0,0),(-1,-1),"MIDDLE")]))
            all_els.append(outer)
        all_els.append(Spacer(1,0.2*cm))

        # Year + pattern
        all_els.append(Paragraph(
            f"Latest Year: <b>{latest.get('year','')}</b>  .  "
            f"Capital Pattern: <b>{latest.get('capital_allocation_pattern','--')}</b>  .  "
            f"ICR: <b>{latest.get('icr_label','--')}</b>",
            ParagraphStyle("det", fontName="Helvetica", fontSize=8, textColor=GREY)
        ))
        all_els.append(Spacer(1,0.15*cm))
        all_els.append(Paragraph(
            "Nifty 100 Financial Intelligence Platform . v1.0", S["f"]))
        all_els.append(PageBreak())

    doc.build(all_els)
    count = len(cos)
    logger.info("Portfolio summary PDF: %d pages -> %s", count, out)
    return out


if __name__ == "__main__":
    build_portfolio_pdf()
