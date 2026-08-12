"""
src/reports/tearsheet.py
Day 33-34 -- Company Tearsheet PDF Generator.
2-page A4 PDF using ReportLab.
Usage:
    python src/reports/tearsheet.py                        # test 5 companies
    python src/reports/tearsheet.py --all                  # all 92 companies
"""

import argparse, logging, os, sqlite3, sys
from io import BytesIO
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    BaseDocTemplate, Frame, HRFlowable, Image, PageBreak,
    PageTemplate, Paragraph, Spacer, Table, TableStyle,
)

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"),
                    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s")
logger = logging.getLogger(__name__)

DB_PATH  = os.getenv("DB_PATH",      "data/nifty100.db")
OUT_DIR  = Path(os.getenv("REPORTS_DIR","reports")) / "tearsheets"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# -- Palette -------------------------------------------------------------------
NAVY  = colors.HexColor("#0D2137")
BLUE  = colors.HexColor("#1565C0")
LBLUE = colors.HexColor("#E3F2FD")
GREEN = colors.HexColor("#2E7D32")
LGR   = colors.HexColor("#E8F5E9")
RED   = colors.HexColor("#C62828")
LRED  = colors.HexColor("#FFEBEE")
AMBER = colors.HexColor("#F57F17")
GREY  = colors.HexColor("#607D8B")
WHITE = colors.white

PAGE_W, PAGE_H = A4
M  = 1.5*cm
UW = PAGE_W - 2*M

# -- Styles --------------------------------------------------------------------
S = {
    "h1":    ParagraphStyle("h1",  fontName="Helvetica-Bold", fontSize=16, textColor=WHITE,  spaceAfter=2),
    "sub":   ParagraphStyle("sub", fontName="Helvetica",      fontSize=9,  textColor=LBLUE,  spaceAfter=2),
    "sec":   ParagraphStyle("sec", fontName="Helvetica-Bold", fontSize=10, textColor=BLUE,   spaceBefore=6, spaceAfter=3),
    "body":  ParagraphStyle("body",fontName="Helvetica",      fontSize=8,  textColor=colors.black, spaceAfter=2, wordWrap="LTR"),
    "kl":    ParagraphStyle("kl",  fontName="Helvetica-Bold", fontSize=7,  textColor=GREY,   alignment=TA_CENTER),
    "kv":    ParagraphStyle("kv",  fontName="Helvetica-Bold", fontSize=13, textColor=BLUE,   alignment=TA_CENTER),
    "pro":   ParagraphStyle("pro", fontName="Helvetica",      fontSize=7.5,textColor=GREEN,  spaceAfter=2, leftIndent=6, wordWrap="LTR"),
    "con":   ParagraphStyle("con", fontName="Helvetica",      fontSize=7.5,textColor=RED,    spaceAfter=2, leftIndent=6, wordWrap="LTR"),
    "cap":   ParagraphStyle("cap", fontName="Helvetica-Bold", fontSize=9,  textColor=BLUE,   alignment=TA_CENTER),
    "foot":  ParagraphStyle("ft",  fontName="Helvetica",      fontSize=6,  textColor=GREY,   alignment=TA_CENTER),
    "score": ParagraphStyle("sc",  fontName="Helvetica-Bold", fontSize=9,  alignment=TA_CENTER),
}


def _fmt(v, d=1, sfx=""):
    try:
        f = float(v)
        return "N/A" if np.isnan(f) else f"{f:.{d}f}{sfx}"
    except: return "N/A"


def _chart(fig) -> BytesIO:
    buf = BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return buf


def _rev_chart(pl, w=8):
    fig, ax = plt.subplots(figsize=(w/2.54, 3.2))
    yrs = pl["year"].astype(str).tolist()
    rev = pd.to_numeric(pl["sales"],      errors="coerce").fillna(0).tolist()
    np_ = pd.to_numeric(pl["net_profit"], errors="coerce").fillna(0).tolist()
    x   = range(len(yrs)); bw = 0.35
    ax.bar([i-bw/2 for i in x], rev, bw, label="Revenue",    color="#1565C0", alpha=0.85)
    ax.bar([i+bw/2 for i in x], np_,  bw, label="Net Profit", color="#43A047", alpha=0.85)
    ax.set_xticks(list(x)); ax.set_xticks(range(len(yrs)))
    ax.set_xticklabels([y[-5:] for y in yrs], rotation=45, fontsize=6)
    ax.set_ylabel("INR Cr", fontsize=7); ax.set_title("Revenue & Net Profit", fontsize=8, fontweight="bold")
    ax.legend(fontsize=6); ax.tick_params(axis="y", labelsize=6)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    fig.tight_layout(); return _chart(fig)


def _roe_chart(fr, w=8):
    fig, ax = plt.subplots(figsize=(w/2.54, 3.2))
    yrs  = fr["year"].astype(str).tolist()
    roe  = pd.to_numeric(fr["return_on_equity_pct"],  errors="coerce").tolist()
    roce = pd.to_numeric(fr["return_on_capital_pct"], errors="coerce").tolist()
    ax.plot(yrs, roe,  "o-",  color="#1565C0", lw=2,   label="ROE %",  markersize=4)
    ax.plot(yrs, roce, "s--", color="#43A047", lw=1.5, label="ROCE %", markersize=4)
    ax.axhline(15, color="#C62828", ls="--", lw=0.8, alpha=0.6)
    ax.set_xticks(range(len(yrs))); ax.set_xticks(range(len(yrs)))
    ax.set_xticklabels([y[-5:] for y in yrs], rotation=45, fontsize=6)
    ax.set_ylabel("%", fontsize=7); ax.set_title("ROE & ROCE Trend", fontsize=8, fontweight="bold")
    ax.legend(fontsize=6); ax.tick_params(axis="y", labelsize=6)
    ax.grid(ls="--", alpha=0.4)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    fig.tight_layout(); return _chart(fig)


def _cf_chart(cf, w=8):
    latest = cf.iloc[-1]
    vals   = [float(latest.get("operating_activity") or 0),
              float(latest.get("investing_activity")  or 0),
              float(latest.get("financing_activity")  or 0),
              float(latest.get("net_cash_flow")       or 0)]
    labels = ["CFO","CFI","CFF","Net CF"]
    clrs   = ["#1565C0" if v>=0 else "#C62828" for v in vals]
    fig, ax = plt.subplots(figsize=(w/2.54, 3.0))
    bars = ax.bar(labels, vals, color=clrs, alpha=0.85)
    ax.axhline(0, color="black", lw=0.8)
    for bar, val in zip(bars, vals):
        lbl = f"{val/1000:.1f}K" if abs(val)>=1000 else str(int(val))
        ax.text(bar.get_x()+bar.get_width()/2, bar.get_height()+(max(vals)*0.03 if max(vals)>0 else 1),
                lbl, ha="center", va="bottom", fontsize=6)
    ax.set_title(f"Cash Flow ({latest['year']})", fontsize=8, fontweight="bold")
    ax.set_ylabel("INR Cr", fontsize=7); ax.tick_params(axis="y", labelsize=6)
    ax.grid(axis="y", ls="--", alpha=0.4)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    fig.tight_layout(); return _chart(fig)


def _bs_chart(bs, w=8):
    fig, ax = plt.subplots(figsize=(w/2.54, 3.0))
    yrs  = bs["year"].astype(str).tolist()
    eq   = (pd.to_numeric(bs["equity_capital"], errors="coerce").fillna(0) +
            pd.to_numeric(bs.get("reserves", pd.Series([0]*len(bs))), errors="coerce").fillna(0))
    bor  = pd.to_numeric(bs["borrowings"],       errors="coerce").fillna(0)
    oth  = pd.to_numeric(bs.get("other_liabilities", pd.Series([0]*len(bs))), errors="coerce").fillna(0)
    ax.bar(yrs, eq,  label="Equity", color="#1565C0", alpha=0.85)
    ax.bar(yrs, bor, bottom=eq,      label="Debt",   color="#C62828", alpha=0.75)
    ax.bar(yrs, oth, bottom=eq+bor,  label="Other",  color="#90A4AE", alpha=0.65)
    ax.set_xticks(range(len(yrs)))
    ax.set_xticklabels([y[-5:] for y in yrs], rotation=45, fontsize=6)
    ax.set_ylabel("INR Cr", fontsize=7); ax.set_title("Balance Sheet Composition", fontsize=8, fontweight="bold")
    ax.legend(fontsize=6); ax.tick_params(axis="y", labelsize=6)
    ax.grid(axis="y", ls="--", alpha=0.4)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    fig.tight_layout(); return _chart(fig)


# -- Document builder ----------------------------------------------------------

def build_elements(ticker, co, fr, pl, bs, cf, pc, sector, sub_sector):
    els    = []
    latest = fr.iloc[-1] if not fr.empty else pd.Series(dtype=object)
    iw     = UW/2 - 0.2*cm

    # PAGE 1 -----------------------------------------------------
    hdr = Table([[
        Paragraph(f"<b>{co.get('company_name','')}</b>", S["h1"]),
        Paragraph(f"NSE: {ticker} . {sector} . {sub_sector}", S["sub"]),
    ]], colWidths=[UW*0.65, UW*0.35])
    hdr.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),NAVY),("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("LEFTPADDING",(0,0),(-1,-1),10),("TOPPADDING",(0,0),(-1,-1),10),
        ("BOTTOMPADDING",(0,0),(-1,-1),10),
    ]))
    els.append(hdr); els.append(Spacer(1,0.3*cm))

    # KPI tiles
    kpi_rows = []
    for row_defs in [
        [("ROE %",_fmt(latest.get("return_on_equity_pct"),1,"%")),
         ("ROCE %",_fmt(latest.get("return_on_capital_pct"),1,"%")),
         ("Net Margin %",_fmt(latest.get("net_profit_margin_pct"),1,"%"))],
        [("D/E (x)",_fmt(latest.get("debt_to_equity"),2,"x")),
         ("Rev CAGR 5yr",_fmt(latest.get("revenue_cagr_5yr"),1,"%")),
         ("FCF (INRCr)",_fmt(latest.get("free_cash_flow_cr"),0))],
    ]:
        kpi_rows.append([[Paragraph(lbl,S["kl"]),Paragraph(val,S["kv"])] for lbl,val in row_defs])

    kt = Table(kpi_rows, colWidths=[UW/3]*3, rowHeights=[1.4*cm]*2)
    kt.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),LBLUE),("BOX",(0,0),(-1,-1),0.5,BLUE),
        ("INNERGRID",(0,0),(-1,-1),0.3,WHITE),("ALIGN",(0,0),(-1,-1),"CENTER"),
        ("VALIGN",(0,0),(-1,-1),"MIDDLE"),("TOPPADDING",(0,0),(-1,-1),4),
    ]))
    els.append(kt); els.append(Spacer(1,0.3*cm))

    # Charts
    if not pl.empty and not fr.empty:
        b1 = _rev_chart(pl, UW/2*2.54)
        b2 = _roe_chart(fr, UW/2*2.54)
        ct = Table([[Image(b1,width=iw,height=4*cm), Image(b2,width=iw,height=4*cm)]],
                   colWidths=[iw+0.2*cm]*2)
        ct.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP")]))
        els.append(ct); els.append(Spacer(1,0.2*cm))

    # Quality score
    sc = float(latest.get("composite_quality_score") or 0)
    band = "Excellent" if sc>=80 else "Good" if sc>=65 else "Average" if sc>=50 else "Weak"
    clr  = GREEN if sc>=65 else AMBER if sc>=50 else RED
    s_score = ParagraphStyle("sc2", fontName="Helvetica-Bold", fontSize=9,
                              textColor=clr, alignment=TA_CENTER)
    els.append(Paragraph(f"Quality Score: {sc:.1f}/100 -- {band}", s_score))
    els.append(PageBreak())

    # PAGE 2 -----------------------------------------------------
    p2h = Table([[Paragraph(f"<b>{co.get('company_name','')}</b> -- Financial Detail", S["sec"]),
                  Paragraph(f"NSE: {ticker} . {latest.get('year','')}", S["body"])]],
                colWidths=[UW*0.7, UW*0.3])
    p2h.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),LBLUE),
                              ("LEFTPADDING",(0,0),(-1,-1),8),("TOPPADDING",(0,0),(-1,-1),5),
                              ("BOTTOMPADDING",(0,0),(-1,-1),5)]))
    els.append(p2h); els.append(Spacer(1,0.2*cm))

    cells = []
    if not bs.empty:  cells.append(Image(_bs_chart(bs, UW/2*2.54), width=iw, height=3.8*cm))
    if not cf.empty:  cells.append(Image(_cf_chart(cf, UW/2*2.54), width=iw, height=3.8*cm))
    if cells:
        cells += [""]*(2-len(cells))
        c2t = Table([cells], colWidths=[iw+0.2*cm]*2)
        c2t.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP")]))
        els.append(c2t); els.append(Spacer(1,0.2*cm))

    # Pros & Cons
    pros = pc[pc["type"]=="pro"]["text"].tolist()[:5]
    cons = pc[pc["type"]=="con"]["text"].tolist()[:5]
    cw   = UW/2 - 0.1*cm

    pch = Table([[
        Paragraph("[+] INVESTMENT PROS", ParagraphStyle("ph",fontName="Helvetica-Bold",fontSize=8,textColor=GREEN)),
        Paragraph("[-] INVESTMENT CONS", ParagraphStyle("ch",fontName="Helvetica-Bold",fontSize=8,textColor=RED)),
    ]], colWidths=[cw+0.2*cm]*2)
    pch.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(0,0),LGRE:=PatternFill if False else LGRE if False else LGRE if False else (lambda x: x)(LGRE if (LGRE:=colors.HexColor("#E8F5E9")) else LGRE)),
        ("BACKGROUND",(0,0),(0,0),colors.HexColor("#E8F5E9")),
        ("BACKGROUND",(1,0),(1,0),colors.HexColor("#FFEBEE")),
        ("LEFTPADDING",(0,0),(-1,-1),6),("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4),
    ]))
    els.append(pch)

    pc_rows = []
    for i in range(max(len(pros),len(cons),1)):
        p_cell = Paragraph(f"[+] {pros[i]}", S["pro"]) if i<len(pros) else Paragraph("",S["body"])
        c_cell = Paragraph(f"[-] {cons[i]}", S["con"]) if i<len(cons) else Paragraph("",S["body"])
        pc_rows.append([p_cell, c_cell])

    pct = Table(pc_rows, colWidths=[cw+0.2*cm]*2)
    pct.setStyle(TableStyle([
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("BACKGROUND",(0,0),(0,-1),colors.HexColor("#E8F5E9")),
        ("BACKGROUND",(1,0),(1,-1),colors.HexColor("#FFEBEE")),
        ("LEFTPADDING",(0,0),(-1,-1),6),("TOPPADDING",(0,0),(-1,-1),2),
        ("BOTTOMPADDING",(0,0),(-1,-1),2),
        ("WORDWRAP",(0,0),(-1,-1),True),
    ]))
    els.append(pct); els.append(Spacer(1,0.3*cm))

    cap = latest.get("capital_allocation_pattern","Unknown")
    cbt = Table([[Paragraph(f"Capital Allocation: {cap}", S["cap"])]], colWidths=[UW])
    cbt.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),LBLUE),("BOX",(0,0),(-1,-1),0.5,BLUE),
        ("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),
    ]))
    els.append(cbt); els.append(Spacer(1,0.2*cm))
    els.append(HRFlowable(width=UW, thickness=0.5, color=GREY))
    els.append(Paragraph(
        "Nifty 100 Financial Intelligence Platform . v1.0 . Data Analytics Division . "
        "All values in INR Crore . Market cap data SIMULATED", S["foot"]))
    return els


def generate_tearsheet(ticker, conn) -> Path | None:
    ticker = ticker.upper().strip()
    co_df  = pd.read_sql(f"SELECT * FROM companies WHERE id='{ticker}'", conn)
    if co_df.empty: return None
    co = co_df.iloc[0]

    fr = pd.read_sql(f"SELECT * FROM financial_ratios WHERE company_id='{ticker}' ORDER BY year", conn)
    pl = pd.read_sql(f"SELECT * FROM profitandloss  WHERE company_id='{ticker}' ORDER BY year", conn)
    bs = pd.read_sql(f"SELECT * FROM balancesheet   WHERE company_id='{ticker}' ORDER BY year", conn)
    cf = pd.read_sql(f"SELECT * FROM cashflow       WHERE company_id='{ticker}' ORDER BY year", conn)

    # Try pros_cons_generated table, else empty
    try:
        pc = pd.read_sql(
            f"SELECT type,text FROM pros_cons_generated WHERE company_id='{ticker}' AND confidence_pct>=60 ORDER BY type", conn)
    except Exception:
        pc = pd.DataFrame(columns=["type","text"])

    if len(pl) < 3:
        logger.info("Skipping %s -- < 3 years P&L", ticker)
        return None

    sec_r = pd.read_sql(f"SELECT broad_sector,sub_sector FROM sectors WHERE company_id='{ticker}'", conn)
    sector    = sec_r["broad_sector"].iloc[0] if not sec_r.empty else ""
    sub_sector= sec_r["sub_sector"].iloc[0]   if not sec_r.empty else ""

    out = OUT_DIR / f"{ticker}_tearsheet.pdf"
    doc = BaseDocTemplate(str(out), pagesize=A4,
                          leftMargin=M, rightMargin=M, topMargin=M, bottomMargin=M,
                          title=f"{ticker} Tearsheet")
    doc.addPageTemplates([PageTemplate(id="main", frames=[Frame(M,M,UW,PAGE_H-2*M,id="main")])])
    doc.build(build_elements(ticker,co,fr,pl,bs,cf,pc,sector,sub_sector))
    return out


def run_batch(tickers=None):
    conn = sqlite3.connect(DB_PATH)
    if tickers is None:
        tickers = [r[0] for r in conn.execute("SELECT id FROM companies ORDER BY id").fetchall()]

    generated, skipped = 0, []
    for t in tickers:
        r = generate_tearsheet(t, conn)
        if r: generated += 1
        else:  skipped.append(t)

    pd.DataFrame({"ticker": skipped}).to_csv("output/skipped_tearsheets.csv", index=False)
    logger.info("Tearsheets generated: %d/%d  |  Skipped: %d", generated, len(tickers), len(skipped))
    conn.close()
    return generated


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--tickers", nargs="*", default=["TCS","HDFCBANK","RELIANCE","SUNPHARMA","TATASTEEL"])
    args = ap.parse_args()
    run_batch() if args.all else run_batch(args.tickers)
