"""pages/03_screener.py -- Investment Screener Screen"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import io
import pandas as pd
import streamlit as st
import yaml

from dashboard.utils.db import get_latest_ratios, fmt

st.markdown("##  Investment Screener")
st.caption("Filter all 92 companies across 10 metrics. Results update live.")

# -- Load config ---------------------------------------------------------------
_ROOT = Path(__file__).parent.parent.parent.parent
cfg_path = _ROOT / "config" / "screener_config.yaml"
config = yaml.safe_load(open(cfg_path)) if cfg_path.exists() else {}
presets = config.get("presets", {})

# -- Data ----------------------------------------------------------------------
df = get_latest_ratios()

# -- Preset buttons ------------------------------------------------------------
st.markdown('<div class="section-header">Quick Presets</div>', unsafe_allow_html=True)
preset_cols = st.columns(6)
preset_names = list(presets.keys())
preset_labels = [presets[p]["label"] for p in preset_names]

selected_preset = None
for i, (name, label) in enumerate(zip(preset_names, preset_labels)):
    if preset_cols[i].button(label, use_container_width=True, key=f"preset_{name}"):
        selected_preset = name

# -- Sidebar sliders -----------------------------------------------------------
with st.sidebar:
    st.markdown("### Filter Thresholds")

    # Auto-fill from preset
    preset_defaults = {}
    if selected_preset and selected_preset in presets:
        f = presets[selected_preset].get("filters", {})
        preset_defaults = {k: v for k, v in f.items()}

    def _default(key: str, side: str, fallback: float) -> float:
        pd_val = preset_defaults.get(key, {}).get(side)
        return float(pd_val) if pd_val is not None else fallback

    roe_min   = st.slider("ROE min (%)",           0.0, 50.0, _default("roe","min",0.0),  0.5)
    de_max    = st.slider("D/E max (x)",            0.0, 10.0, _default("de","max",10.0),  0.1)
    fcf_min   = st.slider("FCF min (INR Cr)",     -50000.0, 50000.0, _default("fcf","min",-50000.0), 1000.0)
    rcagr_min = st.slider("Rev CAGR 5yr min (%)",  0.0, 40.0, _default("revenue_cagr_5yr","min",0.0), 0.5)
    pcagr_min = st.slider("PAT CAGR 5yr min (%)",  0.0, 40.0, _default("pat_cagr_5yr","min",0.0), 0.5)
    opm_min   = st.slider("OPM min (%)",            0.0, 50.0, _default("opm","min",0.0),  0.5)
    pe_max    = st.slider("P/E max (x)",            0.0, 100.0, 100.0, 1.0)
    dy_min    = st.slider("Dividend Yield min (%)", 0.0, 5.0,  0.0,   0.1)

    de_exempt = st.checkbox("Exempt Financials from D/E filter", value=True)

# -- Apply filters -------------------------------------------------------------
fin_mask = df["broad_sector"] == "Financials"
result   = df.copy()

def _num(col):
    return pd.to_numeric(result[col], errors="coerce") if col in result.columns else pd.Series(dtype=float)

result = result[_num("return_on_equity_pct") >= roe_min]
if de_exempt:
    result = result[(fin_mask.reindex(result.index, fill_value=False)) |
                    (_num("debt_to_equity") <= de_max)]
else:
    result = result[_num("debt_to_equity") <= de_max]

result = result[_num("free_cash_flow_cr") >= fcf_min]
result = result[_num("revenue_cagr_5yr")  >= rcagr_min]
result = result[_num("pat_cagr_5yr")      >= pcagr_min]
result = result[_num("operating_profit_margin_pct") >= opm_min]
if "pe_ratio" in result.columns:
    result = result[_num("pe_ratio") <= pe_max]
if "dividend_yield_pct" in result.columns:
    result = result[_num("dividend_yield_pct") >= dy_min]

# -- Results table -------------------------------------------------------------
count = len(result)
color = "green" if 15 <= count <= 50 else "amber" if count > 0 else "red"
st.markdown(
    f'<span class="badge-{color}"> {count} companies match your filters</span>',
    unsafe_allow_html=True
)
st.markdown("")

display_cols = [c for c in [
    "company_id", "company_name", "broad_sector",
    "return_on_equity_pct", "return_on_capital_pct",
    "net_profit_margin_pct", "debt_to_equity", "interest_coverage",
    "free_cash_flow_cr", "revenue_cagr_5yr", "pat_cagr_5yr",
    "pe_ratio", "dividend_yield_pct", "composite_quality_score",
] if c in result.columns]

display_df = result[display_cols].copy().sort_values(
    "composite_quality_score", ascending=False, na_position="last"
).reset_index(drop=True)

display_df.columns = [c.replace("_", " ").replace("pct", "%").title()
                      for c in display_df.columns]

st.dataframe(display_df, use_container_width=True, hide_index=True)

# -- CSV download --------------------------------------------------------------
csv_buf = io.StringIO()
display_df.to_csv(csv_buf, index=False)
st.download_button(
    " Download CSV",
    data=csv_buf.getvalue(),
    file_name="screener_results.csv",
    mime="text/csv",
    type="primary",
)

# -- Score distribution of results ---------------------------------------------
if not result.empty:
    import plotly.express as px
    st.markdown("---")
    st.markdown('<div class="section-header">Quality Score Distribution (Filtered Results)</div>',
                unsafe_allow_html=True)
    fig = px.histogram(
        result, x="composite_quality_score", nbins=15,
        color_discrete_sequence=["#1565C0"],
        labels={"composite_quality_score": "Quality Score"},
    )
    fig.update_layout(height=250, margin=dict(t=10, b=20))
    st.plotly_chart(fig, use_container_width=True)
