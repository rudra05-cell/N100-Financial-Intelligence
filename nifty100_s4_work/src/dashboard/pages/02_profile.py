"""pages/02_profile.py -- Company Profile Screen"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from dashboard.utils.db import (
    get_companies, get_company, get_ratios, get_pl, get_bs, get_cf,
    get_pros_cons, get_valuation, fmt
)

st.markdown("##  Company Profile")

# -- Company search ------------------------------------------------------------
cos_df = get_companies()
options = [f"{row['id']} -- {row['company_name']}" for _, row in cos_df.iterrows()]

with st.sidebar:
    st.markdown("### Company Search")
    selection = st.selectbox("Search by ticker or name", options, index=0)

ticker = selection.split(" -- ")[0].strip()
co     = get_company(ticker)

if co is None:
    st.error(f"[!] Ticker **{ticker}** not found -- please try another.")
    st.stop()

# -- Company header card -------------------------------------------------------
st.markdown(f"""
<div class="company-header">
  <h2>{co['company_name']}</h2>
  <p>
    <b>{ticker}</b> &nbsp;.&nbsp;
    {co.get('broad_sector','--')} &nbsp;.&nbsp;
    {co.get('sub_sector','--')} &nbsp;.&nbsp;
    NSE Listed
  </p>
</div>
""", unsafe_allow_html=True)

# -- KPI tiles -- latest year ---------------------------------------------------
ratios = get_ratios(ticker)
if ratios.empty:
    st.warning("No ratio data available for this company.")
    st.stop()

latest = ratios.iloc[-1]

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("ROE",           fmt(latest.get("return_on_equity_pct"), 1, "%"))
k2.metric("ROCE",          fmt(latest.get("return_on_capital_pct"), 1, "%"))
k3.metric("Net Margin",    fmt(latest.get("net_profit_margin_pct"), 1, "%"))
k4.metric("D/E Ratio",     fmt(latest.get("debt_to_equity"), 2, "x"))
k5.metric("Rev CAGR 5yr",  fmt(latest.get("revenue_cagr_5yr"), 1, "%"))
k6.metric("FCF (INRCr)",     fmt(latest.get("free_cash_flow_cr"), 0))

# Quality score badge
score = latest.get("composite_quality_score")
if score:
    s = float(score)
    band  = "Excellent " if s >= 80 else "Good [PASS]" if s >= 65 else "Average [!]" if s >= 50 else "Weak "
    color = "green" if s >= 65 else "amber" if s >= 50 else "red"
    st.markdown(
        f'Quality Score: <span class="badge-{color}">{s:.1f} / 100 -- {band}</span>',
        unsafe_allow_html=True
    )

st.markdown("---")

# -- Revenue & Profit 10-year bar chart ---------------------------------------
pl = get_pl(ticker)

if not pl.empty:
    st.markdown('<div class="section-header">Revenue & Net Profit (INR Crore)</div>',
                unsafe_allow_html=True)
    fig_rev = make_subplots(specs=[[{"secondary_y": False}]])
    fig_rev.add_trace(go.Bar(
        x=pl["year"], y=pd.to_numeric(pl["sales"], errors="coerce"),
        name="Revenue", marker_color="#1565C0", opacity=0.85,
    ))
    fig_rev.add_trace(go.Bar(
        x=pl["year"], y=pd.to_numeric(pl["net_profit"], errors="coerce"),
        name="Net Profit", marker_color="#43A047", opacity=0.85,
    ))
    fig_rev.update_layout(
        barmode="group", height=350,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(t=20, b=20), plot_bgcolor="white",
        yaxis=dict(gridcolor="#E0E0E0", title="INR Crore"),
    )
    st.plotly_chart(fig_rev, use_container_width=True)

    # -- ROE / ROCE dual-line chart -------------------------------------------
    st.markdown('<div class="section-header">ROE & ROCE Trend (%)</div>',
                unsafe_allow_html=True)
    roe_series  = pd.to_numeric(ratios["return_on_equity_pct"], errors="coerce")
    roce_series = pd.to_numeric(ratios["return_on_capital_pct"], errors="coerce")

    fig_roe = go.Figure()
    fig_roe.add_trace(go.Scatter(
        x=ratios["year"], y=roe_series, name="ROE %",
        line=dict(color="#1565C0", width=2.5), mode="lines+markers"
    ))
    fig_roe.add_trace(go.Scatter(
        x=ratios["year"], y=roce_series, name="ROCE %",
        line=dict(color="#43A047", width=2.5, dash="dot"), mode="lines+markers"
    ))
    fig_roe.add_hline(y=15, line_dash="dash", line_color="#E53935",
                      annotation_text="15% threshold", annotation_position="bottom right")
    fig_roe.update_layout(
        height=300, plot_bgcolor="white",
        yaxis=dict(gridcolor="#E0E0E0", title="%"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        margin=dict(t=20, b=20),
    )
    st.plotly_chart(fig_roe, use_container_width=True)

# -- About + Pros & Cons -------------------------------------------------------
col_a, col_b = st.columns([1, 1], gap="large")

with col_a:
    st.markdown('<div class="section-header">About</div>', unsafe_allow_html=True)
    about = co.get("about_company")
    if about and str(about) != "nan":
        st.markdown(str(about)[:800] + ("…" if len(str(about)) > 800 else ""))
    else:
        st.caption("No description available.")

with col_b:
    st.markdown('<div class="section-header">Pros & Cons</div>', unsafe_allow_html=True)
    pc = get_pros_cons(ticker)
    if pc.empty:
        st.caption("No qualitative data available for this company.")
    else:
        for _, row in pc.iterrows():
            if row.get("pros") and str(row["pros"]) not in ("nan", "None"):
                st.markdown(f"[PASS] {row['pros']}")
            if row.get("cons") and str(row["cons"]) not in ("nan", "None"):
                st.markdown(f"[FAIL] {row['cons']}")

# -- Cash Flow bar chart -------------------------------------------------------
st.markdown("---")
cf = get_cf(ticker)
if not cf.empty:
    st.markdown('<div class="section-header">Cash Flow Breakdown (INR Crore)</div>',
                unsafe_allow_html=True)
    fig_cf = go.Figure()
    for col, name, color in [
        ("operating_activity", "CFO", "#1565C0"),
        ("investing_activity", "CFI", "#F57F17"),
        ("financing_activity", "CFF", "#7B1FA2"),
    ]:
        fig_cf.add_trace(go.Bar(
            x=cf["year"], y=pd.to_numeric(cf[col], errors="coerce"),
            name=name, marker_color=color, opacity=0.85,
        ))
    fig_cf.update_layout(
        barmode="group", height=300, plot_bgcolor="white",
        yaxis=dict(gridcolor="#E0E0E0", title="INR Crore", zeroline=True),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        margin=dict(t=20, b=20),
    )
    st.plotly_chart(fig_cf, use_container_width=True)

# -- Balance sheet composition -------------------------------------------------
bs = get_bs(ticker)
if not bs.empty:
    st.markdown('<div class="section-header">Balance Sheet Composition (INR Crore)</div>',
                unsafe_allow_html=True)
    fig_bs = go.Figure()
    for col, name, color in [
        ("fixed_assets", "Fixed Assets", "#1565C0"),
        ("investments",  "Investments",  "#43A047"),
        ("other_asset",  "Other Assets", "#90A4AE"),
    ]:
        fig_bs.add_trace(go.Bar(
            x=bs["year"], y=pd.to_numeric(bs[col], errors="coerce"),
            name=name, marker_color=color,
        ))
    fig_bs.update_layout(
        barmode="stack", height=300, plot_bgcolor="white",
        yaxis=dict(gridcolor="#E0E0E0", title="INR Crore"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        margin=dict(t=20, b=20),
    )
    st.plotly_chart(fig_bs, use_container_width=True)

# -- Valuation multiples -------------------------------------------------------
val = get_valuation(ticker)
if not val.empty:
    st.markdown("---")
    st.markdown('<div class="section-header">Valuation Multiples</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="sim-notice">[!] Stock price and market cap data is SIMULATED for educational purposes.</div>',
                unsafe_allow_html=True)
    v1, v2, v3 = st.columns(3)
    latest_val = val.iloc[-1]
    v1.metric("P/E Ratio",  fmt(latest_val.get("pe_ratio"), 1, "x"))
    v2.metric("P/B Ratio",  fmt(latest_val.get("pb_ratio"), 1, "x"))
    v3.metric("EV/EBITDA",  fmt(latest_val.get("ev_ebitda"), 1, "x"))

    fig_pe = go.Figure(go.Scatter(
        x=val["year"], y=pd.to_numeric(val["pe_ratio"], errors="coerce"),
        mode="lines+markers", line=dict(color="#1565C0", width=2),
        name="P/E Ratio"
    ))
    fig_pe.update_layout(
        height=250, plot_bgcolor="white",
        title="P/E Ratio Trend (Simulated)",
        yaxis=dict(gridcolor="#E0E0E0"),
        margin=dict(t=40, b=20),
    )
    st.plotly_chart(fig_pe, use_container_width=True)
