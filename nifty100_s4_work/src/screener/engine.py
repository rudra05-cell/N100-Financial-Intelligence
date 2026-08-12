"""
src/screener/engine.py
Day 15-17 -- Investment Screener Engine.
Loads screener_config.yaml, applies threshold filters to financial_ratios,
computes composite quality score, generates screener_output.xlsx.

Usage:
    python src/screener/engine.py
"""

import logging
import os
import sqlite3
import sys
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import yaml
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).parent.parent / "analytics"))

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)

DB_PATH     = os.getenv("DB_PATH",     "data/nifty100.db")
CONFIG_PATH = os.getenv("CONFIG_PATH", "config/screener_config.yaml")
OUTPUT_DIR  = os.getenv("OUTPUT_DIR",  "output")


# ------------------------------------------------------------------------------
# Data loading
# ------------------------------------------------------------------------------

def load_screener_data(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    Join financial_ratios (latest year per company) with market_cap,
    sectors, companies, and profitandloss for sales column.
    Returns one row per company.
    """
    ratios = pd.read_sql("""
        SELECT fr.*
        FROM financial_ratios fr
        INNER JOIN (
            SELECT company_id, MAX(year) AS max_year
            FROM financial_ratios GROUP BY company_id
        ) latest ON fr.company_id = latest.company_id AND fr.year = latest.max_year
    """, conn)

    mc = pd.read_sql("""
        SELECT mc.company_id, mc.pe_ratio, mc.pb_ratio,
               mc.dividend_yield_pct, mc.market_cap_crore, mc.ev_ebitda
        FROM market_cap mc
        INNER JOIN (
            SELECT company_id, MAX(year) AS max_year
            FROM market_cap GROUP BY company_id
        ) latest ON mc.company_id = latest.company_id AND mc.year = latest.max_year
    """, conn)

    pl_sales = pd.read_sql("""
        SELECT pl.company_id, pl.sales, pl.dividend_payout
        FROM profitandloss pl
        INNER JOIN (
            SELECT company_id, MAX(year) AS max_year
            FROM profitandloss GROUP BY company_id
        ) latest ON pl.company_id = latest.company_id AND pl.year = latest.max_year
    """, conn)

    sec = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)
    cos = pd.read_sql("SELECT id AS company_id, company_name FROM companies", conn)

    df = (ratios
          .merge(mc,       on="company_id", how="left")
          .merge(pl_sales, on="company_id", how="left", suffixes=("", "_pl"))
          .merge(sec,      on="company_id", how="left")
          .merge(cos,      on="company_id", how="left"))

    # Use pl sales if not in ratios
    if "sales_pl" in df.columns:
        df["sales"] = df.get("sales_pl", df.get("sales"))

    logger.info("Screener data loaded: %d companies", len(df))
    return df


def load_config(path: str = CONFIG_PATH) -> dict:
    with open(path, "r") as f:
        return yaml.safe_load(f)


# ------------------------------------------------------------------------------
# Filter engine
# ------------------------------------------------------------------------------

DISPLAY_COLS = [
    "company_id", "company_name", "broad_sector",
    "return_on_equity_pct", "return_on_capital_pct", "net_profit_margin_pct",
    "operating_profit_margin_pct", "debt_to_equity", "interest_coverage", "icr_label",
    "free_cash_flow_cr", "revenue_cagr_5yr", "revenue_cagr_3yr",
    "pat_cagr_5yr", "eps_cagr_5yr", "asset_turnover",
    "pe_ratio", "pb_ratio", "dividend_yield_pct", "market_cap_crore",
    "composite_quality_score", "capital_allocation_pattern", "sales",
]


def _to_num(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def apply_filters(df: pd.DataFrame, filters: dict, config: dict) -> pd.DataFrame:
    """
    Apply threshold filters from a preset definition.
    Handles:
      - min/max thresholds
      - D/E exempt sectors (Financials skip D/E filter)
      - ICR: 'Debt Free' label always passes ICR min filter
    """
    exempt_sectors = set(config.get("settings", {}).get("de_exempt_sectors", ["Financials"]))
    result = df.copy()

    col_map = config.get("metric_columns", {})

    for metric, rule in filters.items():
        col = col_map.get(metric, metric)
        if col not in result.columns:
            logger.warning("Column '%s' (metric '%s') not found -- skipping filter", col, metric)
            continue

        is_de_filter    = metric == "de"
        de_exempt_flag  = rule.get("de_exempt", False)
        is_icr_filter   = metric == "icr"

        vals = _to_num(result[col])

        if "min" in rule:
            if is_icr_filter:
                # Debt Free always passes ICR min
                debt_free_mask = result.get("icr_label", pd.Series("", index=result.index)) == "Debt Free"
                mask = debt_free_mask | (vals >= rule["min"])
            elif is_de_filter and de_exempt_flag:
                financial_mask = result["broad_sector"].isin(exempt_sectors)
                mask = financial_mask | (vals >= rule["min"])
            else:
                mask = vals >= rule["min"]
            result = result[mask | vals.isna().eq(False) & mask]

        if "max" in rule:
            if is_de_filter and de_exempt_flag:
                financial_mask = result["broad_sector"].isin(exempt_sectors)
                mask = financial_mask | (vals <= rule["max"])
            else:
                mask = vals <= rule["max"]
            result = result[mask]

    return result


def run_preset(
    df: pd.DataFrame, preset_name: str, config: dict
) -> pd.DataFrame:
    """Run a single named preset. Returns sorted DataFrame."""
    presets = config.get("presets", {})
    if preset_name not in presets:
        raise ValueError(f"Preset '{preset_name}' not in config")

    preset   = presets[preset_name]
    filters  = preset.get("filters", {})
    rank_by  = preset.get("rank_by", "composite_quality_score")
    rank_col = config.get("metric_columns", {}).get(rank_by, rank_by)

    filtered = apply_filters(df, filters, config)

    available_cols = [c for c in DISPLAY_COLS if c in filtered.columns]
    filtered = filtered[available_cols].copy()

    if rank_col in filtered.columns:
        filtered = filtered.sort_values(
            rank_col, ascending=(preset.get("rank_order", "desc") == "asc"), na_position="last"
        )

    filtered.insert(0, "rank", range(1, len(filtered) + 1))
    logger.info("Preset '%s': %d companies", preset["label"], len(filtered))
    return filtered


def run_all_presets(df: pd.DataFrame, config: dict) -> dict[str, pd.DataFrame]:
    """Run all 6 preset screeners. Returns dict {preset_name: DataFrame}."""
    results = {}
    for name in config.get("presets", {}):
        results[name] = run_preset(df, name, config)
    return results


# ------------------------------------------------------------------------------
# Excel export with colour-coding
# ------------------------------------------------------------------------------

# Colour fills
GREEN_FILL  = PatternFill("solid", fgColor="C8E6C9")   # passes threshold
RED_FILL    = PatternFill("solid", fgColor="FFCDD2")   # fails threshold
HEADER_FILL = PatternFill("solid", fgColor="1565C0")   # deep blue header
GOLD_FILL   = PatternFill("solid", fgColor="FFF9C4")   # benchmark row

HEADER_FONT = Font(bold=True, color="FFFFFF", size=10)
BOLD_FONT   = Font(bold=True, size=10)
THIN_BORDER = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"),  bottom=Side(style="thin"),
)

# Columns that should be green if HIGH, red if LOW
GOOD_IF_HIGH = {
    "return_on_equity_pct", "return_on_capital_pct", "net_profit_margin_pct",
    "operating_profit_margin_pct", "free_cash_flow_cr", "revenue_cagr_5yr",
    "pat_cagr_5yr", "eps_cagr_5yr", "composite_quality_score",
    "asset_turnover", "dividend_yield_pct",
}
# Columns that should be green if LOW
GOOD_IF_LOW  = {"debt_to_equity", "pe_ratio", "pb_ratio"}

# Thresholds for colour-coding (column -> threshold value)
COL_THRESHOLDS = {
    "return_on_equity_pct":       15.0,
    "return_on_capital_pct":      15.0,
    "net_profit_margin_pct":      10.0,
    "operating_profit_margin_pct":15.0,
    "debt_to_equity":              1.0,
    "free_cash_flow_cr":           0.0,
    "revenue_cagr_5yr":           10.0,
    "pat_cagr_5yr":               10.0,
    "composite_quality_score":    50.0,
    "dividend_yield_pct":          2.0,
    "pe_ratio":                   25.0,
}


def _fmt(val) -> str:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return "--"
    if isinstance(val, float):
        return f"{val:.2f}"
    return str(val)


def _cell_fill(col: str, val) -> Optional[PatternFill]:
    """Return green or red fill based on whether value is good or bad."""
    threshold = COL_THRESHOLDS.get(col)
    if threshold is None or val is None:
        return None
    try:
        v = float(val)
    except (ValueError, TypeError):
        return None
    if col in GOOD_IF_HIGH:
        return GREEN_FILL if v >= threshold else RED_FILL
    if col in GOOD_IF_LOW:
        return GREEN_FILL if v <= threshold else RED_FILL
    return None


def export_screener_excel(
    preset_results: dict[str, pd.DataFrame],
    config: dict,
    output_path: str,
) -> None:
    """
    Write screener_output.xlsx -- one sheet per preset.
    Cells are colour-coded green (passes threshold) / red (fails).
    """
    wb = Workbook()
    wb.remove(wb.active)   # remove default sheet

    presets_cfg = config.get("presets", {})

    for preset_name, df in preset_results.items():
        label  = presets_cfg.get(preset_name, {}).get("label", preset_name)
        desc   = presets_cfg.get(preset_name, {}).get("description", "")
        ws     = wb.create_sheet(title=label[:31])   # Excel sheet name max 31 chars

        # -- Title row ------------------------------------------
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(df.columns))
        title_cell = ws.cell(row=1, column=1,
                             value=f"Nifty 100 Screener -- {label}  |  {len(df)} companies  |  {desc}")
        title_cell.font = Font(bold=True, size=12, color="1565C0")
        title_cell.alignment = Alignment(horizontal="center")

        # -- Header row -----------------------------------------
        for c_idx, col in enumerate(df.columns, 1):
            cell = ws.cell(row=2, column=c_idx, value=col.replace("_", " ").title())
            cell.fill   = HEADER_FILL
            cell.font   = HEADER_FONT
            cell.alignment = Alignment(horizontal="center", wrap_text=True)
            cell.border = THIN_BORDER

        # -- Data rows ------------------------------------------
        for r_idx, row in enumerate(df.itertuples(index=False), 3):
            for c_idx, col in enumerate(df.columns, 1):
                val  = getattr(row, col) if col in df.columns else None
                disp = _fmt(val)
                cell = ws.cell(row=r_idx, column=c_idx, value=disp)
                cell.alignment = Alignment(horizontal="center")
                cell.border = THIN_BORDER

                fill = _cell_fill(col, val)
                if fill:
                    cell.fill = fill

        # -- Column widths --------------------------------------
        for c_idx, col in enumerate(df.columns, 1):
            ws.column_dimensions[get_column_letter(c_idx)].width = max(
                12, min(22, len(col) + 2)
            )

        # Freeze header rows
        ws.freeze_panes = "A3"

    wb.save(output_path)
    logger.info("Saved screener_output.xlsx: %d sheets -> %s", len(preset_results), output_path)


# ------------------------------------------------------------------------------
# Main
# ------------------------------------------------------------------------------

def run_screener():
    conn   = sqlite3.connect(DB_PATH)
    config = load_config(CONFIG_PATH)
    _ensure_market_cap_in_db(conn)
    df = load_screener_data(conn)

    results = run_all_presets(df, config)

    # Print summary
    logger.info("=" * 50)
    for name, res in results.items():
        label = config["presets"][name]["label"]
        logger.info("%-30s  %d companies", label, len(res))
    logger.info("=" * 50)

    out_path = f"{OUTPUT_DIR}/screener_output.xlsx"
    export_screener_excel(results, config, out_path)

    conn.close()
    return results, df


def _ensure_market_cap_in_db(conn: sqlite3.Connection):
    """Load market_cap.xlsx into DB if table is empty."""
    count = conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='market_cap'"
    ).fetchone()[0]
    if count == 0 or conn.execute("SELECT COUNT(*) FROM market_cap").fetchone()[0] == 0:
        mc = pd.read_excel("data/supporting/market_cap.xlsx")
        mc["company_id"] = mc["company_id"].str.strip().str.upper()
        mc.to_sql("market_cap", conn, if_exists="replace", index=False)
        conn.commit()
        logger.info("market_cap loaded: %d rows", len(mc))


if __name__ == "__main__":
    run_screener()
