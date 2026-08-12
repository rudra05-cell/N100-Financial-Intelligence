"""pages/04_peers.py -- Peer Comparison Screen"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.utils.db import get_peer_groups, get_peer_members, fmt

st.markdown("##  Peer Comparison")
st.caption("Percentile rankings and radar charts for all 11 peer groups.")

# -- Sidebar selectors ---------------------------------------------------------
with st.sidebar:
    st.markdown("### Peer Group")
    groups = get_peer_groups()
    if not groups:
        st.error("No peer group data found.")
        st.stop()
    selected_group = st.selectbox("Select Peer Group", groups)

# -- Load members --------------------------------------------------------------
members = get_peer_members(selected_group)

if members.empty:
    st.warning(f"No data found for peer group: **{selected_group}**")
    st.stop()

st.markdown(f"### {selected_group}  --  {len(members)} companies")

# -- Side-by-side KPI table ----------------------------------------------------
st.markdown('<div class="section-header">KPI Comparison Table</div>', unsafe_allow_html=True)

display_cols = [c for c in [
    "company_id", "company_name",
    "return_on_equity_pct", "return_on_capital_pct",
    "net_profit_margin_pct", "debt_to_equity", "interest_coverage",
    "free_cash_flow_cr", "revenue_cagr_5yr", "pat_cagr_5yr",
    "asset_turnover", "composite_quality_score",
] if c in members.columns]

tbl = members[display_cols].copy()
tbl.columns = [c.replace("_pct","_%").replace("_"," ").title() for c in tbl.columns]

st.dataframe(
    tbl.reset_index(drop=True),
    use_container_width=True,
    hide_index=True,
)

st.markdown("---")

# -- Company selector for radar ------------------------------------------------
with st.sidebar:
    st.markdown("### Radar Chart")
    selected_co = st.selectbox(
        "Select company",
        members["company_id"].tolist(),
        index=0
    )

# -- Radar chart -- Plotly Scatterpolar ----------------------------------------
st.markdown('<div class="section-header">Radar Chart -- vs Peer Group Average</div>',
            unsafe_allow_html=True)

RADAR_AXES = [
    ("return_on_equity_pct",    "ROE %"),
    ("return_on_capital_pct",   "ROCE %"),
    ("net_profit_margin_pct",   "NPM %"),
    ("revenue_cagr_5yr",        "Rev CAGR"),
    ("pat_cagr_5yr",            "PAT CAGR"),
    ("asset_turnover",          "Asset T/O"),
    ("composite_quality_score", "Quality Score"),
    ("free_cash_flow_cr",       "FCF"),
]

def _normalise(members_df: pd.DataFrame, col: str) -> pd.Series:
    vals = pd.to_numeric(members_df[col], errors="coerce")
    mn, mx = vals.min(), vals.max()
    if mx == mn:
        return pd.Series([0.5] * len(vals), index=vals.index)
    return ((vals - mn) / (mx - mn)).clip(0, 1)

axes_cols  = [a[0] for a in RADAR_AXES]
axes_lbls  = [a[1] for a in RADAR_AXES]

available  = [a for a in axes_cols if a in members.columns]
if available:
    co_row  = members[members["company_id"] == selected_co].iloc[0] if selected_co in members["company_id"].values else members.iloc[0]
    co_vals, avg_vals = [], []

    for col in available:
        norm = _normalise(members, col)
        co_idx  = members.index[members["company_id"] == selected_co]
        co_val  = float(norm.loc[co_idx[0]]) if len(co_idx) > 0 else 0.5
        avg_val = float(norm.mean())
        co_vals.append(co_val)
        avg_vals.append(avg_val)

    labels = [axes_lbls[axes_cols.index(c)] for c in available]
    co_vals  += co_vals[:1]
    avg_vals += avg_vals[:1]
    labels   += labels[:1]

    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=avg_vals, theta=labels, fill="toself",
        name="Peer Avg", line=dict(color="#90A4AE", dash="dot", width=2),
        fillcolor="rgba(144,164,174,0.15)",
    ))
    fig.add_trace(go.Scatterpolar(
        r=co_vals, theta=labels, fill="toself",
        name=selected_co, line=dict(color="#1565C0", width=3),
        fillcolor="rgba(21,101,192,0.20)",
    ))
    fig.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 1],
                            tickvals=[0, 0.25, 0.5, 0.75, 1],
                            ticktext=["0", "25", "50", "75", "100"]),
            angularaxis=dict(tickfont=dict(size=12, color="#1A237E")),
            bgcolor="#F8F9FA",
        ),
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=-0.15),
        height=500,
        title=dict(text=f"{selected_co} vs {selected_group} Peer Average",
                   font=dict(size=15, color="#1A237E")),
        margin=dict(t=60, b=60),
    )
    st.plotly_chart(fig, use_container_width=True)

# -- Percentile bar comparison -------------------------------------------------
st.markdown("---")
st.markdown('<div class="section-header">Metric Percentile Rankings within Group</div>',
            unsafe_allow_html=True)

import plotly.express as px
import sqlite3

_ROOT = Path(__file__).parent.parent.parent.parent
conn  = sqlite3.connect(str(_ROOT / "data" / "nifty100.db"))
pctls = pd.read_sql(f"""
    SELECT company_id, metric, percentile_rank
    FROM peer_percentiles
    WHERE peer_group_name = '{selected_group}'
    AND company_id = '{selected_co}'
""", conn)
conn.close()

if not pctls.empty:
    pctls["percentile_pct"] = (pctls["percentile_rank"] * 100).round(1)
    pctls["metric_label"] = pctls["metric"].str.replace("_pct","").str.replace("_"," ").str.title()
    pctls["color"] = pctls["percentile_rank"].apply(
        lambda x: "#2E7D32" if x >= 0.75 else "#F9A825" if x >= 0.25 else "#C62828"
    )

    fig_bar = px.bar(
        pctls.sort_values("percentile_pct"),
        x="percentile_pct", y="metric_label", orientation="h",
        color="percentile_pct",
        color_continuous_scale=[[0,"#C62828"],[0.5,"#F9A825"],[1,"#2E7D32"]],
        range_color=[0, 100],
        labels={"percentile_pct": "Percentile Rank (0-100)", "metric_label": ""},
        title=f"{selected_co} -- Percentile Rank in {selected_group}",
    )
    fig_bar.add_vline(x=75, line_dash="dash", line_color="#2E7D32",
                      annotation_text="Top quartile", annotation_position="top")
    fig_bar.add_vline(x=25, line_dash="dash", line_color="#C62828",
                      annotation_text="Bottom quartile", annotation_position="top")
    fig_bar.update_layout(height=380, coloraxis_showscale=False,
                           margin=dict(t=50, b=20))
    st.plotly_chart(fig_bar, use_container_width=True)
else:
    st.info(f"Percentile data not yet available for {selected_co} in {selected_group}.")
