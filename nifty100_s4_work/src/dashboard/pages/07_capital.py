"""pages/07_capital.py -- Capital Allocation Map Screen"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.utils.db import get_capital_allocation

st.markdown("##  Capital Allocation Map")
st.caption(
    "8-pattern classifier based on signs of CFO / CFI / CFF. "
    "Click a pattern in the treemap to filter the company list below."
)

# -- Data ----------------------------------------------------------------------
df = get_capital_allocation()

if df.empty:
    st.error("No capital allocation data found.")
    st.stop()

# -- Pattern explanation cards -------------------------------------------------
PATTERN_INFO = {
    "Reinvestor":           ("", "CFO>0, CFI<0, CFF<0", "Ops fund capex + debt repay -- ideal mature company"),
    "Mixed":                ("", "CFO>0, CFI<0, CFF>0", "Ops fund capex, also raising finance"),
    "Growth Funded by Debt":("", "CFO<0, CFI<0, CFF>0", "Burning cash, raising capital for growth"),
    "Distress Signal":      ("", "CFO<0, CFI>0, CFF>0", "Ops negative, selling assets + raising funds"),
    "Liquidating Assets":   ("", "CFO>0, CFI>0, CFF<0", "Selling assets + paying debt"),
    "Cash Accumulator":     ("", "CFO>0, CFI>0, CFF>0", "All positive -- hoarding cash"),
    "Asset Recycler":       ("", "CFO<0, CFI>0, CFF<0", "Selling assets to fund operations/debt"),
    "Pre-Revenue":          ("", "CFO<0, CFI<0, CFF<0", "All outflows -- early stage or declining"),
}

with st.expander(" Pattern Guide", expanded=False):
    for pattern, (emoji, signs, desc) in PATTERN_INFO.items():
        count = int((df["pattern_label"] == pattern).sum())
        st.markdown(f"**{emoji} {pattern}** ({count} cos)  .  `{signs}`  -- {desc}")

# -- Treemap -------------------------------------------------------------------
st.markdown('<div class="section-header">Capital Allocation Treemap</div>',
            unsafe_allow_html=True)

# Add value column for treemap sizing
df["value"] = 1
treemap_df = df.copy()
treemap_df["pattern_label"] = treemap_df["pattern_label"].fillna("Unknown")

fig = px.treemap(
    treemap_df,
    path=["pattern_label", "company_id"],
    values="value",
    color="pattern_label",
    color_discrete_map={
        "Reinvestor":            "#1B5E20",
        "Mixed":                 "#1565C0",
        "Growth Funded by Debt": "#F57F17",
        "Distress Signal":       "#C62828",
        "Liquidating Assets":    "#E65100",
        "Cash Accumulator":      "#4A148C",
        "Asset Recycler":        "#78909C",
        "Pre-Revenue":           "#37474F",
        "Unknown":               "#B0BEC5",
    },
    hover_data={"broad_sector": True},
    custom_data=["company_name", "broad_sector", "cfo_sign", "cfi_sign", "cff_sign"],
)
fig.update_traces(
    hovertemplate=(
        "<b>%{label}</b><br>"
        "Company: %{customdata[0]}<br>"
        "Sector: %{customdata[1]}<br>"
        "Signs: CFO%{customdata[2]} CFI%{customdata[3]} CFF%{customdata[4]}<extra></extra>"
    ),
    textinfo="label",
    textfont=dict(size=11),
)
fig.update_layout(height=500, margin=dict(t=10, b=10, l=10, r=10))
st.plotly_chart(fig, use_container_width=True)

# -- Pattern filter + company list ---------------------------------------------
st.markdown("---")
st.markdown('<div class="section-header">Filter by Pattern</div>', unsafe_allow_html=True)

patterns   = sorted(df["pattern_label"].dropna().unique().tolist())
selected_p = st.selectbox("Select Pattern", ["All"] + patterns)

if selected_p == "All":
    filtered = df
else:
    filtered = df[df["pattern_label"] == selected_p]

st.markdown(
    f'<span class="badge-blue"> {len(filtered)} companies</span>',
    unsafe_allow_html=True
)
st.markdown("")

display = filtered[["company_id","company_name","broad_sector",
                     "pattern_label","cfo_sign","cfi_sign","cff_sign"]].copy()
display.columns = ["Ticker","Company","Sector","Pattern","CFO","CFI","CFF"]
st.dataframe(display.reset_index(drop=True), use_container_width=True, hide_index=True)

# -- Pattern count bar ---------------------------------------------------------
st.markdown("---")
st.markdown('<div class="section-header">Pattern Distribution</div>', unsafe_allow_html=True)

counts = df["pattern_label"].value_counts().reset_index()
counts.columns = ["Pattern", "Count"]
counts["color"] = counts["Pattern"].map({
    "Reinvestor": "#1B5E20", "Mixed": "#1565C0",
    "Growth Funded by Debt": "#F57F17", "Distress Signal": "#C62828",
    "Liquidating Assets": "#E65100", "Cash Accumulator": "#4A148C",
    "Asset Recycler": "#78909C", "Pre-Revenue": "#37474F",
}).fillna("#B0BEC5")

fig_bar = px.bar(
    counts.sort_values("Count"),
    x="Count", y="Pattern", orientation="h",
    color="Pattern",
    color_discrete_map=dict(zip(counts["Pattern"], counts["color"])),
    labels={"Count": "Number of Companies", "Pattern": ""},
)
fig_bar.update_layout(height=360, showlegend=False,
                       margin=dict(t=10, b=10))
st.plotly_chart(fig_bar, use_container_width=True)
