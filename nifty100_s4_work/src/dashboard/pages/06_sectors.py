"""pages/06_sectors.py -- Sector Analysis Screen"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.utils.db import get_sectors, get_sector_companies, fmt

st.markdown("##  Sector Analysis")
st.caption("Sector-level KPIs, bubble chart (Revenue vs ROE), and company rankings.")

# -- Sidebar -------------------------------------------------------------------
secs = get_sectors()

with st.sidebar:
    st.markdown("### Sector")
    selected_sector = st.selectbox("Select Sector", secs["broad_sector"].tolist())
    bubble_size_metric = st.selectbox(
        "Bubble Size", ["Market Cap", "Revenue", "FCF"], index=0
    )

# -- Universe bubble chart -----------------------------------------------------
st.markdown('<div class="section-header">All Sectors -- Revenue vs ROE Bubble Chart</div>',
            unsafe_allow_html=True)
st.markdown('<div class="sim-notice">[!] Market cap data is SIMULATED.</div>',
            unsafe_allow_html=True)

# Build universe dataset
all_cos_data = []
for s in secs["broad_sector"].tolist():
    cos_s = get_sector_companies(s)
    if not cos_s.empty:
        all_cos_data.append(cos_s)

if all_cos_data:
    universe = pd.concat(all_cos_data, ignore_index=True)
    size_col = {
        "Market Cap": "market_cap_crore",
        "Revenue":    "sales",
        "FCF":        "free_cash_flow_cr",
    }.get(bubble_size_metric, "market_cap_crore")

    bubble_df = universe.copy()
    bubble_df["sales"] = pd.to_numeric(bubble_df.get("sales"), errors="coerce")
    bubble_df["return_on_equity_pct"] = pd.to_numeric(bubble_df.get("return_on_equity_pct"), errors="coerce")
    bubble_df[size_col] = pd.to_numeric(bubble_df.get(size_col, pd.Series(dtype=float)), errors="coerce").fillna(10000)
    bubble_df = bubble_df.dropna(subset=["sales", "return_on_equity_pct"])

    fig_bubble = px.scatter(
        bubble_df,
        x="sales", y="return_on_equity_pct",
        size=size_col, color="broad_sector",
        hover_name="company_id",
        hover_data={"company_name": True, "broad_sector": True,
                    "composite_quality_score": ":.1f",
                    "sales": ":,.0f", "return_on_equity_pct": ":.1f"},
        size_max=50,
        labels={"sales": "Revenue (INR Cr)", "return_on_equity_pct": "ROE %",
                "broad_sector": "Sector"},
        color_discrete_sequence=px.colors.qualitative.Set2,
    )
    fig_bubble.update_layout(
        height=480, plot_bgcolor="white",
        xaxis=dict(gridcolor="#E0E0E0", title="Revenue (INR Crore)"),
        yaxis=dict(gridcolor="#E0E0E0", title="ROE %"),
        legend=dict(orientation="h", yanchor="bottom", y=-0.35),
        margin=dict(t=20, b=80),
    )
    st.plotly_chart(fig_bubble, use_container_width=True)

st.markdown("---")

# -- Selected sector detail ----------------------------------------------------
st.markdown(f'<div class="section-header">{selected_sector} -- Company Rankings</div>',
            unsafe_allow_html=True)

sec_cos = get_sector_companies(selected_sector)

if sec_cos.empty:
    st.info(f"No data for {selected_sector}.")
else:
    # Sector KPI tiles
    roe_m = pd.to_numeric(sec_cos["return_on_equity_pct"], errors="coerce").median()
    npm_m = pd.to_numeric(sec_cos["net_profit_margin_pct"], errors="coerce").median()
    de_m  = pd.to_numeric(sec_cos["debt_to_equity"], errors="coerce").median()
    cagr_m= pd.to_numeric(sec_cos["revenue_cagr_5yr"], errors="coerce").median()

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Sector Median ROE",        fmt(roe_m, 1, "%"))
    m2.metric("Sector Median NPM",        fmt(npm_m, 1, "%"))
    m3.metric("Sector Median D/E",        fmt(de_m,  2, "x"))
    m4.metric("Sector Median Rev CAGR",   fmt(cagr_m,1, "%"))

    # Company table
    display = sec_cos[[c for c in [
        "company_id", "company_name", "sub_sector",
        "return_on_equity_pct", "net_profit_margin_pct",
        "debt_to_equity", "revenue_cagr_5yr",
        "free_cash_flow_cr", "composite_quality_score",
    ] if c in sec_cos.columns]].copy()
    display.columns = [c.replace("_pct","_%").replace("_"," ").title() for c in display.columns]
    st.dataframe(display.reset_index(drop=True), use_container_width=True, hide_index=True)

    # Sector median KPI bar chart
    st.markdown('<div class="section-header">Sector Median KPIs -- All Sectors</div>',
                unsafe_allow_html=True)

    metric_opt = st.selectbox(
        "KPI to compare across sectors",
        ["median_roe", "median_npm", "median_de", "median_rev_cagr", "avg_score"],
        format_func=lambda x: {
            "median_roe":      "Median ROE %",
            "median_npm":      "Median NPM %",
            "median_de":       "Median D/E",
            "median_rev_cagr": "Median Rev CAGR 5yr %",
            "avg_score":       "Avg Quality Score",
        }.get(x, x)
    )

    fig_bar = px.bar(
        secs.sort_values(metric_opt, ascending=True),
        x=metric_opt, y="broad_sector", orientation="h",
        color=metric_opt, color_continuous_scale="Blues",
        labels={metric_opt: metric_opt.replace("_"," ").title(), "broad_sector": ""},
    )
    fig_bar.update_layout(height=380, coloraxis_showscale=False,
                           margin=dict(t=20, b=20))
    st.plotly_chart(fig_bar, use_container_width=True)
