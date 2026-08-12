"""
src/analytics/peer.py
Day 18-20 -- Peer Comparison Engine.
Computes PERCENT_RANK for 10 metrics within each of 11 peer groups.
Generates peer_percentiles SQLite table and peer_comparison.xlsx.

Usage:
    python src/analytics/peer.py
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

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)

DB_PATH    = os.getenv("DB_PATH",   "data/nifty100.db")
OUTPUT_DIR = os.getenv("OUTPUT_DIR","output")

# -- 10 metrics for peer ranking -----------------------------------------------
PEER_METRICS = [
    "return_on_equity_pct",
    "return_on_capital_pct",
    "net_profit_margin_pct",
    "debt_to_equity",          # inverted -- lower is better
    "free_cash_flow_cr",
    "pat_cagr_5yr",
    "revenue_cagr_5yr",
    "eps_cagr_5yr",
    "interest_coverage",
    "asset_turnover",
]
INVERT_METRICS = {"debt_to_equity"}   # lower = better -> invert percentile

# 8 axes for radar chart
RADAR_AXES = [
    "return_on_equity_pct",
    "return_on_capital_pct",
    "net_profit_margin_pct",
    "debt_to_equity",
    "free_cash_flow_cr",
    "pat_cagr_5yr",
    "revenue_cagr_5yr",
    "composite_quality_score",
]

# Colour fills for Excel
GREEN_FILL  = PatternFill("solid", fgColor="C8E6C9")
YELLOW_FILL = PatternFill("solid", fgColor="FFF9C4")
RED_FILL    = PatternFill("solid", fgColor="FFCDD2")
GOLD_FILL   = PatternFill("solid", fgColor="FFD54F")
HEADER_FILL = PatternFill("solid", fgColor="1565C0")
MEDIAN_FILL = PatternFill("solid", fgColor="E3F2FD")

HEADER_FONT = Font(bold=True, color="FFFFFF", size=10)
BOLD_FONT   = Font(bold=True, size=10)
THIN_BORDER = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"),  bottom=Side(style="thin"),
)


# ------------------------------------------------------------------------------
# Data loading
# ------------------------------------------------------------------------------

def load_peer_data(conn: sqlite3.Connection) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load financial_ratios (latest year), peer_groups, companies."""
    ratios = pd.read_sql("""
        SELECT fr.*
        FROM financial_ratios fr
        INNER JOIN (
            SELECT company_id, MAX(year) AS max_year
            FROM financial_ratios GROUP BY company_id
        ) latest ON fr.company_id = latest.company_id AND fr.year = latest.max_year
    """, conn)

    peer_groups = pd.read_excel("data/supporting/peer_groups.xlsx")
    peer_groups["company_id"] = peer_groups["company_id"].str.strip().str.upper()

    companies = pd.read_sql("SELECT id AS company_id, company_name FROM companies", conn)

    return ratios, peer_groups, companies


# ------------------------------------------------------------------------------
# Percentile computation
# ------------------------------------------------------------------------------

def percent_rank(series: pd.Series) -> pd.Series:
    """PERCENT_RANK: 0.0 (lowest) to 1.0 (highest). Handles ties by averaging ranks."""
    s = pd.to_numeric(series, errors="coerce")
    n = s.notna().sum()
    if n == 0:
        return pd.Series(np.nan, index=series.index)
    ranks = s.rank(method="average", na_option="keep")
    return ((ranks - 1) / (n - 1)).clip(0, 1)


def compute_peer_percentiles(
    ratios: pd.DataFrame,
    peer_groups: pd.DataFrame,
) -> pd.DataFrame:
    """
    Compute PERCENT_RANK for each metric within each peer group.
    Returns long-format DataFrame:
      company_id, peer_group_name, metric, value, percentile_rank, year
    """
    records = []
    year_map = dict(zip(ratios["company_id"], ratios["year"]))

    for group_name, group_df in peer_groups.groupby("peer_group_name"):
        members   = group_df["company_id"].tolist()
        grp_ratios = ratios[ratios["company_id"].isin(members)].copy()

        if len(grp_ratios) == 0:
            logger.warning("No ratio data for peer group '%s'", group_name)
            continue

        for metric in PEER_METRICS:
            if metric not in grp_ratios.columns:
                continue

            vals  = pd.to_numeric(grp_ratios[metric], errors="coerce")
            pctls = percent_rank(vals)

            for i, (_, row) in enumerate(grp_ratios.iterrows()):
                raw_val = vals.iloc[i]
                pctl    = pctls.iloc[i]

                # Invert for metrics where lower = better
                if metric in INVERT_METRICS and not np.isnan(pctl):
                    pctl = 1.0 - pctl

                records.append({
                    "company_id":      row["company_id"],
                    "peer_group_name": group_name,
                    "metric":          metric,
                    "value":           None if pd.isna(raw_val) else round(float(raw_val), 4),
                    "percentile_rank": None if pd.isna(pctl)    else round(float(pctl),    4),
                    "year":            year_map.get(row["company_id"], ""),
                })

    return pd.DataFrame(records)


# ------------------------------------------------------------------------------
# Peer comparison Excel export
# ------------------------------------------------------------------------------

METRIC_DISPLAY_COLS = [
    ("return_on_equity_pct",       "ROE %"),
    ("return_on_capital_pct",      "ROCE %"),
    ("net_profit_margin_pct",      "NPM %"),
    ("operating_profit_margin_pct","OPM %"),
    ("debt_to_equity",             "D/E"),
    ("interest_coverage",          "ICR"),
    ("free_cash_flow_cr",          "FCF (INRCr)"),
    ("revenue_cagr_5yr",           "Rev CAGR 5yr %"),
    ("pat_cagr_5yr",               "PAT CAGR 5yr %"),
    ("eps_cagr_5yr",               "EPS CAGR 5yr %"),
    ("asset_turnover",             "Asset T/O"),
    ("composite_quality_score",    "Quality Score"),
    ("capital_allocation_pattern", "Cap Alloc"),
]


def _pctl_fill(pctl) -> PatternFill:
    if pctl is None or (isinstance(pctl, float) and np.isnan(pctl)):
        return None
    if pctl >= 0.75:
        return GREEN_FILL
    if pctl >= 0.25:
        return YELLOW_FILL
    return RED_FILL


def _fmt(val, decimals: int = 2) -> str:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return "--"
    if isinstance(val, (int, float)):
        return f"{val:.{decimals}f}"
    return str(val)


def export_peer_excel(
    ratios: pd.DataFrame,
    peer_groups: pd.DataFrame,
    companies: pd.DataFrame,
    percentiles_df: pd.DataFrame,
    output_path: str,
) -> None:
    """Generate peer_comparison.xlsx -- 11 sheets, colour-coded percentile ranks."""
    wb = Workbook()
    wb.remove(wb.active)

    for group_name, group_df in peer_groups.groupby("peer_group_name"):
        ws      = wb.create_sheet(title=group_name[:31])
        members = group_df["company_id"].tolist()
        benchmarks = set(group_df[group_df["is_benchmark"] == True]["company_id"].tolist())

        grp_ratios = (
            ratios[ratios["company_id"].isin(members)]
            .merge(companies, on="company_id", how="left")
            .copy()
        )

        # Percentile lookup: metric -> {company_id: pctl}
        pctl_lookup = {}
        grp_pctls = percentiles_df[percentiles_df["peer_group_name"] == group_name]
        for _, prow in grp_pctls.iterrows():
            m = prow["metric"]
            c = prow["company_id"]
            if m not in pctl_lookup:
                pctl_lookup[m] = {}
            pctl_lookup[m][c] = prow["percentile_rank"]

        # -- Title --------------------------------------------
        n_cols = 2 + len(METRIC_DISPLAY_COLS) * 2   # name + metric + pctl per metric
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n_cols)
        tc = ws.cell(row=1, column=1,
                     value=f"Peer Group: {group_name}  |  {len(members)} companies  |  * = Benchmark")
        tc.font      = Font(bold=True, size=12, color="1565C0")
        tc.alignment = Alignment(horizontal="center")

        # -- Sub-header: metric groups -------------------------
        col_offset = 3
        for metric_col, label in METRIC_DISPLAY_COLS:
            ws.cell(row=2, column=col_offset,     value=label).font = HEADER_FONT
            ws.cell(row=2, column=col_offset,     value=label).fill = HEADER_FILL
            ws.cell(row=2, column=col_offset + 1, value="Pctile").fill = PatternFill("solid", fgColor="0D47A1")
            ws.cell(row=2, column=col_offset + 1).font = HEADER_FONT
            col_offset += 2

        # Ticker + Name headers
        for c, h in [(1, "Ticker"), (2, "Company Name")]:
            cell = ws.cell(row=2, column=c, value=h)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT

        # -- Data rows -----------------------------------------
        for r_idx, (_, row) in enumerate(grp_ratios.iterrows(), 3):
            cid         = row["company_id"]
            is_bench    = cid in benchmarks
            row_bg_fill = GOLD_FILL if is_bench else None

            # Ticker
            tc = ws.cell(row=r_idx, column=1, value=f"{'* ' if is_bench else ''}{cid}")
            if row_bg_fill:
                tc.fill = row_bg_fill
            tc.font = Font(bold=is_bench)

            # Name
            nc = ws.cell(row=r_idx, column=2, value=row.get("company_name", cid))
            if row_bg_fill:
                nc.fill = row_bg_fill

            col_offset = 3
            for metric_col, _ in METRIC_DISPLAY_COLS:
                val  = row.get(metric_col)
                pctl = pctl_lookup.get(metric_col, {}).get(cid)

                val_cell  = ws.cell(row=r_idx, column=col_offset,     value=_fmt(val))
                pctl_cell = ws.cell(row=r_idx, column=col_offset + 1, value=_fmt(pctl, 3) if pctl else "--")

                if row_bg_fill:
                    val_cell.fill  = row_bg_fill
                    pctl_cell.fill = row_bg_fill
                else:
                    pfill = _pctl_fill(pctl)
                    if pfill:
                        val_cell.fill  = pfill
                        pctl_cell.fill = pfill

                for cell in [val_cell, pctl_cell]:
                    cell.alignment = Alignment(horizontal="center")
                    cell.border    = THIN_BORDER

                col_offset += 2

        # -- Median summary row --------------------------------
        med_row = len(grp_ratios) + 3
        ws.cell(row=med_row, column=1, value="MEDIAN").font  = BOLD_FONT
        ws.cell(row=med_row, column=1).fill                  = MEDIAN_FILL
        ws.cell(row=med_row, column=2, value="Peer Group Median").fill = MEDIAN_FILL

        col_offset = 3
        for metric_col, _ in METRIC_DISPLAY_COLS:
            try:
                med_val = pd.to_numeric(grp_ratios[metric_col], errors="coerce").median()
                ws.cell(row=med_row, column=col_offset,
                        value=_fmt(med_val)).fill = MEDIAN_FILL
            except Exception:
                pass
            col_offset += 2

        # Column widths
        ws.column_dimensions["A"].width = 12
        ws.column_dimensions["B"].width = 28
        for i in range(3, col_offset):
            ws.column_dimensions[get_column_letter(i)].width = 12

        ws.freeze_panes = "C3"

    wb.save(output_path)
    logger.info("Saved peer_comparison.xlsx: 11 sheets -> %s", output_path)


# ------------------------------------------------------------------------------
# Radar charts (Day 19)
# ------------------------------------------------------------------------------

def generate_radar_charts(
    ratios: pd.DataFrame,
    peer_groups: pd.DataFrame,
    percentiles_df: pd.DataFrame,
    output_dir: str,
) -> int:
    """
    Generate one radar chart PNG per company.
    8 axes: ROE, ROCE, NPM, D/E score, FCF score, PAT CAGR 5yr, Rev CAGR 5yr, Quality Score.
    Shows company values as filled polygon + peer average as dashed outline.
    Returns number of charts generated.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        logger.warning("matplotlib not available -- skipping radar charts")
        return 0

    Path(output_dir).mkdir(parents=True, exist_ok=True)

    # Use percentile-normalised values (0-1) for consistent radar axes
    axes    = RADAR_AXES
    n_axes  = len(axes)
    angles  = np.linspace(0, 2 * np.pi, n_axes, endpoint=False).tolist()
    angles += angles[:1]   # close the polygon

    axis_labels = [
        "ROE", "ROCE", "NPM", "D/E\n(inv)", "FCF",
        "PAT CAGR", "Rev CAGR", "Quality"
    ]

    charts_generated = 0

    for group_name, group_df in peer_groups.groupby("peer_group_name"):
        members = group_df["company_id"].tolist()
        grp     = ratios[ratios["company_id"].isin(members)].copy()
        if grp.empty:
            continue

        # Compute normalised (0-1) values per axis for all members
        norm_df = pd.DataFrame(index=grp.index)
        norm_df["company_id"] = grp["company_id"].values

        for ax in axes:
            if ax not in grp.columns:
                norm_df[ax] = 0.5
                continue
            vals = pd.to_numeric(grp[ax], errors="coerce")
            mn, mx = vals.min(), vals.max()
            if mx == mn:
                norm_df[ax] = 0.5
            else:
                scaled = (vals - mn) / (mx - mn)
                # Invert D/E: lower is better
                if ax == "debt_to_equity":
                    scaled = 1 - scaled
                norm_df[ax] = scaled.clip(0, 1).values

        # Peer average
        peer_avg = [norm_df[ax].mean() for ax in axes]
        peer_avg += peer_avg[:1]

        for _, row in grp.iterrows():
            cid       = row["company_id"]
            co_values = [float(norm_df[norm_df["company_id"] == cid][ax].iloc[0])
                         if cid in norm_df["company_id"].values else 0.5
                         for ax in axes]
            co_values += co_values[:1]

            fig, ax_plot = plt.subplots(figsize=(7, 7), subplot_kw={"polar": True})
            ax_plot.set_facecolor("#F8F9FA")
            fig.patch.set_facecolor("#FFFFFF")

            # Grid lines
            ax_plot.set_ylim(0, 1)
            ax_plot.set_yticks([0.25, 0.5, 0.75, 1.0])
            ax_plot.set_yticklabels(["25", "50", "75", "100"], fontsize=7, color="grey")
            ax_plot.set_xticks(angles[:-1])
            ax_plot.set_xticklabels(axis_labels, fontsize=9, fontweight="bold")
            ax_plot.grid(color="grey", linestyle="--", linewidth=0.5, alpha=0.7)

            # Peer average (dashed)
            ax_plot.plot(angles, peer_avg, "o--", color="#90A4AE",
                         linewidth=1.5, markersize=4, label="Peer Avg", alpha=0.8)
            ax_plot.fill(angles, peer_avg, color="#90A4AE", alpha=0.1)

            # Company polygon
            ax_plot.plot(angles, co_values, "o-", color="#1565C0",
                         linewidth=2.5, markersize=6, label=cid)
            ax_plot.fill(angles, co_values, color="#1565C0", alpha=0.25)

            ax_plot.set_title(
                f"{cid}  --  {group_name}",
                size=13, fontweight="bold", pad=20, color="#1A237E"
            )
            ax_plot.legend(loc="upper right", bbox_to_anchor=(1.3, 1.1), fontsize=9)

            out_path = f"{output_dir}/{cid}_radar.png"
            plt.tight_layout()
            plt.savefig(out_path, dpi=120, bbox_inches="tight",
                        facecolor="white", edgecolor="none")
            plt.close()
            charts_generated += 1

    logger.info("Radar charts generated: %d -> %s/", charts_generated, output_dir)
    return charts_generated


# ------------------------------------------------------------------------------
# Main
# ------------------------------------------------------------------------------

def run_peer_engine():
    conn = sqlite3.connect(DB_PATH)
    ratios, peer_groups, companies = load_peer_data(conn)

    logger.info("Computing peer percentiles for %d groups...",
                peer_groups["peer_group_name"].nunique())
    percentiles_df = compute_peer_percentiles(ratios, peer_groups)

    # Write to SQLite
    percentiles_df.to_sql("peer_percentiles", conn, if_exists="replace", index=False)
    conn.commit()
    logger.info("peer_percentiles table: %d rows", len(percentiles_df))

    # Excel report
    export_peer_excel(
        ratios, peer_groups, companies, percentiles_df,
        output_path=f"{OUTPUT_DIR}/peer_comparison.xlsx",
    )

    # Radar charts
    generate_radar_charts(
        ratios, peer_groups, percentiles_df,
        output_dir="reports/radar_charts",
    )

    conn.close()
    return percentiles_df


if __name__ == "__main__":
    run_peer_engine()
