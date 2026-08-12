"""pages/01_home.py -- Home / Universe Overview Screen"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.utils.db import get_companies, get_latest_ratios, get_sectors, fmt

# -- Data ----------------------------------------------------------------------
df   = get_latest_ratios()
secs = get_sectors()
cos  = get_companies()

st.markdown("##  Nifty 100 -- Universe Overview")
st.markdown(
    "Production-grade fundamental analysis across **92 large-cap Indian companies** . "
    "FY2011-FY2024 . All values in INR Crore"
)

# -- Sidebar year selector -----------------------------------------------------
with st.sidebar:
    st.markdown("### Filters")
    selected_year = st.selectbox(
        "Reference Year", ["2024-03","2023-03","2022-03","2021-03","2020-03","2019-03"],
        index=0
    )

# -- KPI tiles row -------------------------------------------------------------
roe_vals  = pd.to_numeric(df["return_on_equity_pct"], errors="coerce")
de_vals   = pd.to_numeric(df["debt_to_equity"], errors="coerce")
cagr_vals = pd.to_numeric(df["revenue_cagr_5yr"], errors="coerce")
pe_vals   = pd.to_numeric(df.get("pe_ratio", pd.Series(dtype=float)), errors="coerce")
score_vals= pd.to_numeric(df["composite_quality_score"], errors="coerce")
debt_free = int((de_vals == 0).sum())

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric(" Companies",          "92")
k2.metric(" Avg ROE",            fmt(roe_vals.mean(), 1, "%"))
k3.metric(" Median P/E",         fmt(pe_vals.median(), 1, "x"))
k4.metric(" Median D/E",         fmt(de_vals.median(), 2, "x"))
k5.metric(" Med Rev CAGR 5yr",   fmt(cagr_vals.median(), 1, "%"))
k6.metric(" Debt-Free Cos",      str(debt_free))

st.markdown("---")

# -- Main layout: donut | top companies table -----------------------------------
col_left, col_right = st.columns([1, 1], gap="large")

with col_left:
    st.markdown('<div class="section-header">Sector Breakdown</div>', unsafe_allow_html=True)
    if not secs.empty:
        fig_donut = px.pie(
            secs, values="company_count", names="broad_sector",
            hole=0.55,
            color_discrete_sequence=px.colors.qualitative.Set3,
        )
        fig_donut.update_traces(
            textposition="outside", textinfo="label+percent",
            hovertemplate="<b>%{label}</b><br>%{value} companies<br>%{percent}<extra></extra>"
        )
        fig_donut.update_layout(
            showlegend=False, margin=dict(t=10, b=10, l=10, r=10),
            height=360,
            annotations=[dict(text="<b>11<br>Sectors</b>", x=0.5, y=0.5,
                              font_size=15, showarrow=False)]
        )
        st.plotly_chart(fig_donut, use_container_width=True)

with col_right:
    st.markdown('<div class="section-header">Top 10 by Quality Score</div>', unsafe_allow_html=True)
    top10 = df.nlargest(10, "composite_quality_score")[
        ["company_id", "company_name", "broad_sector",
         "return_on_equity_pct", "debt_to_equity",
         "revenue_cagr_5yr", "composite_quality_score"]
    ].copy()
    top10.columns = ["Ticker", "Company", "Sector", "ROE %", "D/E", "Rev CAGR 5yr %", "Score"]
    for col in ["ROE %", "D/E", "Rev CAGR 5yr %", "Score"]:
        top10[col] = pd.to_numeric(top10[col], errors="coerce").round(1)
    st.dataframe(
        top10.reset_index(drop=True),
        use_container_width=True,
        hide_index=True,
    )

st.markdown("---")

# -- Sector KPI bar charts -----------------------------------------------------
st.markdown('<div class="section-header">Sector Median KPIs</div>', unsafe_allow_html=True)

bc1, bc2, bc3 = st.columns(3)

with bc1:
    fig = px.bar(
        secs.sort_values("median_roe", ascending=True),
        x="median_roe", y="broad_sector", orientation="h",
        title="Median ROE % by Sector",
        color="median_roe",
        color_continuous_scale="Blues",
        labels={"median_roe": "ROE %", "broad_sector": ""},
    )
    fig.update_layout(height=380, coloraxis_showscale=False,
                      margin=dict(t=40, b=10, l=10, r=10))
    st.plotly_chart(fig, use_container_width=True)

with bc2:
    fig2 = px.bar(
        secs.sort_values("median_rev_cagr", ascending=True),
        x="median_rev_cagr", y="broad_sector", orientation="h",
        title="Median Revenue CAGR 5yr % by Sector",
        color="median_rev_cagr",
        color_continuous_scale="Greens",
        labels={"median_rev_cagr": "Rev CAGR %", "broad_sector": ""},
    )
    fig2.update_layout(height=380, coloraxis_showscale=False,
                       margin=dict(t=40, b=10, l=10, r=10))
    st.plotly_chart(fig2, use_container_width=True)

with bc3:
    fig3 = px.bar(
        secs.sort_values("avg_score", ascending=True),
        x="avg_score", y="broad_sector", orientation="h",
        title="Avg Quality Score by Sector",
        color="avg_score",
        color_continuous_scale="Purples",
        labels={"avg_score": "Score", "broad_sector": ""},
    )
    fig3.update_layout(height=380, coloraxis_showscale=False,
                       margin=dict(t=40, b=10, l=10, r=10))
    st.plotly_chart(fig3, use_container_width=True)

# -- Score distribution --------------------------------------------------------
st.markdown("---")
st.markdown('<div class="section-header">Quality Score Distribution</div>', unsafe_allow_html=True)

fig_hist = px.histogram(
    df, x="composite_quality_score", nbins=20,
    color_discrete_sequence=["#1565C0"],
    labels={"composite_quality_score": "Quality Score (0-100)"},
    title="Distribution of Composite Quality Scores across 92 Companies",
)
fig_hist.add_vline(x=65, line_dash="dash", line_color="#2E7D32",
                   annotation_text="Good (65+)", annotation_position="top right")
fig_hist.add_vline(x=80, line_dash="dash", line_color="#F57F17",
                   annotation_text="Excellent (80+)", annotation_position="top right")
fig_hist.update_layout(height=300, margin=dict(t=40, b=20))
st.plotly_chart(fig_hist, use_container_width=True)
