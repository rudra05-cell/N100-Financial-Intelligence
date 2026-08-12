"""pages/05_trends.py -- Trend Analysis Screen"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.utils.db import get_companies, get_ratios, get_pl, fmt

st.markdown("##  Trend Analysis")
st.caption("10-year metric trends with YoY % change annotations. Overlay up to 3 metrics.")

# -- Sidebar controls ----------------------------------------------------------
cos_df = get_companies()
options = [f"{row['id']} -- {row['company_name']}" for _, row in cos_df.iterrows()]

with st.sidebar:
    st.markdown("### Controls")
    sel = st.selectbox("Company", options, index=0)
    ticker = sel.split(" -- ")[0].strip()

    AVAILABLE_METRICS = {
        "Revenue (Sales)":          ("pl",     "sales"),
        "Net Profit":               ("pl",     "net_profit"),
        "Operating Profit (EBITDA)":("pl",     "operating_profit"),
        "EPS":                      ("pl",     "eps"),
        "ROE %":                    ("ratios", "return_on_equity_pct"),
        "ROCE %":                   ("ratios", "return_on_capital_pct"),
        "Net Profit Margin %":      ("ratios", "net_profit_margin_pct"),
        "Debt-to-Equity":           ("ratios", "debt_to_equity"),
        "Free Cash Flow":           ("ratios", "free_cash_flow_cr"),
        "Asset Turnover":           ("ratios", "asset_turnover"),
        "Quality Score":            ("ratios", "composite_quality_score"),
    }
    selected_metrics = st.multiselect(
        "Metrics (max 3)", list(AVAILABLE_METRICS.keys()),
        default=["Revenue (Sales)", "Net Profit"],
        max_selections=3,
    )

# -- Load data -----------------------------------------------------------------
pl_df     = get_pl(ticker)
ratios_df = get_ratios(ticker)

if pl_df.empty and ratios_df.empty:
    st.error(f"No data available for **{ticker}**.")
    st.stop()

pl_df["year"]     = pl_df["year"].astype(str)
ratios_df["year"] = ratios_df["year"].astype(str)

# -- Charts --------------------------------------------------------------------
COLORS = ["#1565C0", "#2E7D32", "#E65100"]

if not selected_metrics:
    st.info("Select at least one metric from the sidebar.")
    st.stop()

fig = go.Figure()

for idx, metric_name in enumerate(selected_metrics):
    source, col = AVAILABLE_METRICS[metric_name]
    src_df = pl_df if source == "pl" else ratios_df
    if src_df.empty or col not in src_df.columns:
        st.warning(f"Data not available for **{metric_name}**.")
        continue

    vals = pd.to_numeric(src_df[col], errors="coerce")
    years = src_df["year"].tolist()
    color = COLORS[idx % len(COLORS)]

    # YoY % change annotations
    yoy = vals.pct_change() * 100
    annotations = []
    for i, (y, v, chg) in enumerate(zip(years, vals, yoy)):
        if pd.notna(chg) and i > 0:
            sign = "[UP]" if chg >= 0 else "[DOWN]"
            clr  = "#2E7D32" if chg >= 0 else "#C62828"
            annotations.append(dict(
                x=y, y=float(v) if pd.notna(v) else 0,
                text=f"<span style='color:{clr};font-size:9px'>{sign}{abs(chg):.1f}%</span>",
                showarrow=False, yshift=12,
                xanchor="center",
            ))

    fig.add_trace(go.Scatter(
        x=years, y=vals, name=metric_name,
        mode="lines+markers",
        line=dict(color=color, width=2.5),
        marker=dict(size=7),
        connectgaps=False,
    ))

    for ann in annotations:
        fig.add_annotation(**ann)

fig.update_layout(
    height=450, plot_bgcolor="white",
    legend=dict(orientation="h", yanchor="bottom", y=1.02),
    yaxis=dict(gridcolor="#E0E0E0"),
    xaxis=dict(tickangle=-45),
    margin=dict(t=30, b=40),
    title=f"{ticker} -- {' vs '.join(selected_metrics)} (10-Year Trend)",
)
st.plotly_chart(fig, use_container_width=True)

# -- Data table ----------------------------------------------------------------
st.markdown("---")
st.markdown('<div class="section-header">Raw Data</div>', unsafe_allow_html=True)

table_frames = []
for metric_name in selected_metrics:
    source, col = AVAILABLE_METRICS[metric_name]
    src_df = pl_df if source == "pl" else ratios_df
    if src_df.empty or col not in src_df.columns:
        continue
    tmp = src_df[["year", col]].copy()
    tmp.columns = ["Year", metric_name]
    tmp[metric_name] = pd.to_numeric(tmp[metric_name], errors="coerce").round(2)
    table_frames.append(tmp.set_index("Year"))

if table_frames:
    combined = table_frames[0].join(table_frames[1:], how="outer")
    st.dataframe(combined, use_container_width=True)
