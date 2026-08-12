"""
src/analytics/valuation.py
Day 26 -- Valuation Module.
Computes FCF yield, sector median P/E, overvaluation flags.
Generates valuation_summary.xlsx and valuation_flags.csv.

Usage:
    python src/analytics/valuation.py
    OR: make valuation
"""

import logging
import os
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)

DB_PATH    = os.getenv("DB_PATH",   "data/nifty100.db")
OUTPUT_DIR = os.getenv("OUTPUT_DIR","output")
Path(OUTPUT_DIR).mkdir(exist_ok=True)

# Colour fills
CAUTION_FILL  = PatternFill("solid", fgColor="FFCDD2")   # red-ish
DISCOUNT_FILL = PatternFill("solid", fgColor="C8E6C9")   # green-ish
FAIR_FILL     = PatternFill("solid", fgColor="E3F2FD")   # blue-ish
HEADER_FILL   = PatternFill("solid", fgColor="1565C0")
HEADER_FONT   = Font(bold=True, color="FFFFFF", size=10)
THIN          = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"),  bottom=Side(style="thin"),
)


# ------------------------------------------------------------------------------
# Core computations
# ------------------------------------------------------------------------------

def compute_fcf_yield(fcf_cr: float, market_cap_cr: float) -> float | None:
    """FCF Yield = FCF / Market Cap x 100. None if market cap = 0."""
    if not market_cap_cr or market_cap_cr == 0:
        return None
    return round(fcf_cr / market_cap_cr * 100, 4)


def compute_pe_flag(pe: float, sector_median_pe: float) -> str:
    """
    Caution  : P/E > sector_median x 1.5  (potentially overvalued)
    Discount : P/E < sector_median x 0.7  (potentially undervalued)
    Fair     : otherwise
    """
    if pe is None or sector_median_pe is None or np.isnan(pe) or np.isnan(sector_median_pe):
        return "N/A"
    if pe > sector_median_pe * 1.5:
        return "Caution"
    if pe < sector_median_pe * 0.7:
        return "Discount"
    return "Fair"


def compute_5yr_median_pe(mc_df: pd.DataFrame, company_id: str) -> float | None:
    """5-year median P/E for a company."""
    co_mc = mc_df[mc_df["company_id"] == company_id]
    if co_mc.empty:
        return None
    vals = pd.to_numeric(co_mc["pe_ratio"], errors="coerce").dropna()
    return round(float(vals.median()), 2) if len(vals) > 0 else None


# ------------------------------------------------------------------------------
# Main engine
# ------------------------------------------------------------------------------

def run_valuation_engine() -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)

    # -- Load data -------------------------------------------------
    mc = pd.read_sql("SELECT * FROM market_cap", conn)
    mc["company_id"] = mc["company_id"].astype(str).str.strip().str.upper()
    mc["pe_ratio"]   = pd.to_numeric(mc["pe_ratio"],  errors="coerce")
    mc["pb_ratio"]   = pd.to_numeric(mc["pb_ratio"],  errors="coerce")
    mc["ev_ebitda"]  = pd.to_numeric(mc["ev_ebitda"], errors="coerce")
    mc["market_cap_crore"] = pd.to_numeric(mc["market_cap_crore"], errors="coerce")

    # Latest-year market cap per company
    latest_mc = (
        mc.sort_values("year")
          .groupby("company_id")
          .last()
          .reset_index()
    )

    # Latest-year financial ratios (FCF)
    fr = pd.read_sql("""
        SELECT fr.company_id, fr.free_cash_flow_cr, fr.composite_quality_score,
               fr.revenue_cagr_5yr, fr.return_on_equity_pct
        FROM financial_ratios fr
        INNER JOIN (
            SELECT company_id, MAX(year) AS mx FROM financial_ratios GROUP BY company_id
        ) lyr ON fr.company_id = lyr.company_id AND fr.year = lyr.mx
    """, conn)

    cos = pd.read_sql("SELECT id AS company_id, company_name FROM companies", conn)
    sec = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)

    conn.close()

    # -- Compute sector median P/E ----------------------------------
    latest_mc_sec = latest_mc.merge(sec, on="company_id", how="left")
    sector_median_pe = (
        latest_mc_sec.groupby("broad_sector")["pe_ratio"]
        .median()
        .reset_index()
        .rename(columns={"pe_ratio": "sector_median_pe"})
    )

    # -- Merge all -------------------------------------------------
    df = (latest_mc
          .merge(cos, on="company_id", how="left")
          .merge(sec, on="company_id", how="left")
          .merge(fr,  on="company_id", how="left")
          .merge(sector_median_pe, on="broad_sector", how="left"))

    # -- FCF Yield -------------------------------------------------
    df["fcf_yield_pct"] = df.apply(
        lambda r: compute_fcf_yield(
            float(r["free_cash_flow_cr"]) if pd.notna(r.get("free_cash_flow_cr")) else 0,
            float(r["market_cap_crore"])  if pd.notna(r.get("market_cap_crore"))  else 0,
        ), axis=1
    )

    # -- 5-year median P/E -----------------------------------------
    df["pe_5yr_median"] = df["company_id"].apply(
        lambda c: compute_5yr_median_pe(mc, c)
    )

    # -- P/E vs sector median % ------------------------------------
    df["pe_vs_sector_pct"] = (
        (pd.to_numeric(df["pe_ratio"], errors="coerce") /
         pd.to_numeric(df["sector_median_pe"], errors="coerce") - 1) * 100
    ).round(1)

    # -- Overvaluation flag ----------------------------------------
    df["flag"] = df.apply(
        lambda r: compute_pe_flag(
            r.get("pe_ratio"),
            r.get("sector_median_pe"),
        ), axis=1
    )

    logger.info("Valuation computed: %d companies", len(df))
    logger.info("  Caution (overvalued): %d",  int((df["flag"] == "Caution").sum()))
    logger.info("  Discount (cheap):      %d",  int((df["flag"] == "Discount").sum()))
    logger.info("  Fair:                  %d",  int((df["flag"] == "Fair").sum()))

    # -- Export valuation_summary.xlsx -----------------------------
    out_cols = [
        "company_id", "company_name", "broad_sector",
        "pe_ratio", "pb_ratio", "ev_ebitda", "market_cap_crore",
        "fcf_yield_pct", "pe_5yr_median", "sector_median_pe",
        "pe_vs_sector_pct", "flag",
        "return_on_equity_pct", "revenue_cagr_5yr", "composite_quality_score",
    ]
    out_df = df[[c for c in out_cols if c in df.columns]].copy()

    _export_xlsx(out_df, f"{OUTPUT_DIR}/valuation_summary.xlsx")

    # -- Export valuation_flags.csv --------------------------------
    flags_df = out_df[out_df["flag"].isin(["Caution", "Discount"])].copy()
    flags_df.to_csv(f"{OUTPUT_DIR}/valuation_flags.csv", index=False)
    logger.info("valuation_flags.csv: %d flagged companies", len(flags_df))

    return out_df


# ------------------------------------------------------------------------------
# Excel export
# ------------------------------------------------------------------------------

FLAG_FILLS = {
    "Caution":  CAUTION_FILL,
    "Discount": DISCOUNT_FILL,
    "Fair":     FAIR_FILL,
}

COLUMN_LABELS = {
    "company_id":           "Ticker",
    "company_name":         "Company",
    "broad_sector":         "Sector",
    "pe_ratio":             "P/E (x)",
    "pb_ratio":             "P/B (x)",
    "ev_ebitda":            "EV/EBITDA (x)",
    "market_cap_crore":     "Mkt Cap (INRCr)",
    "fcf_yield_pct":        "FCF Yield %",
    "pe_5yr_median":        "5yr Median P/E",
    "sector_median_pe":     "Sector Median P/E",
    "pe_vs_sector_pct":     "P/E vs Sector %",
    "flag":                 "Flag",
    "return_on_equity_pct": "ROE %",
    "revenue_cagr_5yr":     "Rev CAGR 5yr %",
    "composite_quality_score": "Quality Score",
}


def _fmt(val) -> str:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return "--"
    if isinstance(val, float):
        return f"{val:.2f}"
    return str(val)


def _export_xlsx(df: pd.DataFrame, path: str) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Valuation Summary"

    # -- Title -----------------------------------------------------
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(df.columns))
    tc = ws.cell(row=1, column=1,
                 value="Nifty 100 Financial Intelligence Platform -- Valuation Summary")
    tc.font      = Font(bold=True, size=13, color="1565C0")
    tc.alignment = Alignment(horizontal="center")

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(df.columns))
    sc = ws.cell(row=2, column=1,
                 value="[!]  Stock price and market cap data is SIMULATED for educational purposes")
    sc.font      = Font(italic=True, size=10, color="B71C1C")
    sc.alignment = Alignment(horizontal="center")

    # -- Headers ----------------------------------------------------
    for c_idx, col in enumerate(df.columns, 1):
        cell            = ws.cell(row=3, column=c_idx,
                                  value=COLUMN_LABELS.get(col, col.replace("_"," ").title()))
        cell.fill       = HEADER_FILL
        cell.font       = HEADER_FONT
        cell.alignment  = Alignment(horizontal="center", wrap_text=True)
        cell.border     = THIN

    ws.row_dimensions[3].height = 30

    # -- Data rows --------------------------------------------------
    df_sorted = df.sort_values("flag", key=lambda x: x.map(
        {"Caution": 0, "Discount": 1, "Fair": 2, "N/A": 3}
    ), na_position="last")

    for r_idx, (_, row) in enumerate(df_sorted.iterrows(), 4):
        flag_val = row.get("flag", "Fair")
        row_fill = FLAG_FILLS.get(str(flag_val), FAIR_FILL)

        for c_idx, col in enumerate(df_sorted.columns, 1):
            val  = row.get(col)
            cell = ws.cell(row=r_idx, column=c_idx, value=_fmt(val))
            cell.alignment = Alignment(horizontal="center")
            cell.border    = THIN
            cell.fill      = row_fill
            if col == "flag":
                cell.font = Font(bold=True)

    # -- Column widths ----------------------------------------------
    for c_idx, col in enumerate(df_sorted.columns, 1):
        ws.column_dimensions[get_column_letter(c_idx)].width = max(
            12, min(22, len(COLUMN_LABELS.get(col, col)) + 3)
        )

    # -- Legend ----------------------------------------------------
    leg_row = len(df_sorted) + 5
    ws.cell(row=leg_row, column=1, value="Legend:").font = HEADER_FONT
    for i, (flag, fill, desc) in enumerate([
        ("Caution",  CAUTION_FILL,  "P/E > Sector Median x 1.5 -- potentially overvalued"),
        ("Discount", DISCOUNT_FILL, "P/E < Sector Median x 0.7 -- potentially undervalued"),
        ("Fair",     FAIR_FILL,     "P/E within normal range vs sector peers"),
    ], 1):
        c = ws.cell(row=leg_row + i, column=1, value=flag)
        c.fill = fill
        c.font = Font(bold=True)
        ws.cell(row=leg_row + i, column=2, value=desc)

    ws.freeze_panes = "C4"
    wb.save(path)
    logger.info("Saved valuation_summary.xlsx: %d rows -> %s", len(df_sorted), path)


if __name__ == "__main__":
    run_valuation_engine()
