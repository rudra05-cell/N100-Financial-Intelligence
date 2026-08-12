"""
src/dashboard/app.py
Nifty 100 Financial Intelligence Platform -- Streamlit Dashboard
8-screen analyst-facing web application.

Run:
    streamlit run src/dashboard/app.py
    OR: make dashboard
"""

import sys
from pathlib import Path

# Ensure src is on path for all page imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st

st.set_page_config(
    page_title="Nifty 100 Analytics",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -- Global CSS ----------------------------------------------------------------
st.markdown("""
<style>
/* Main palette */
:root {
    --blue-dark:  #1565C0;
    --blue-mid:   #1976D2;
    --blue-light: #E3F2FD;
    --green:      #2E7D32;
    --red:        #C62828;
    --amber:      #F57F17;
    --grey-bg:    #F8F9FA;
    --card-shadow: 0 2px 8px rgba(0,0,0,0.10);
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #1565C0 0%, #0D47A1 100%);
    color: white;
}
section[data-testid="stSidebar"] .stRadio label,
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] span {
    color: white !important;
}

/* KPI metric cards */
div[data-testid="metric-container"] {
    background: white;
    border-radius: 10px;
    padding: 16px;
    box-shadow: var(--card-shadow);
    border-left: 4px solid var(--blue-mid);
}

/* Section headers */
.section-header {
    font-size: 1.1rem;
    font-weight: 700;
    color: var(--blue-dark);
    border-bottom: 2px solid var(--blue-light);
    padding-bottom: 6px;
    margin: 20px 0 12px 0;
}

/* Status badges */
.badge-green  { background:#E8F5E9; color:#2E7D32; padding:3px 10px; border-radius:12px; font-weight:600; font-size:0.85rem; }
.badge-red    { background:#FFEBEE; color:#C62828; padding:3px 10px; border-radius:12px; font-weight:600; font-size:0.85rem; }
.badge-amber  { background:#FFF8E1; color:#F57F17; padding:3px 10px; border-radius:12px; font-weight:600; font-size:0.85rem; }
.badge-blue   { background:#E3F2FD; color:#1565C0; padding:3px 10px; border-radius:12px; font-weight:600; font-size:0.85rem; }

/* Company card header */
.company-header {
    background: linear-gradient(135deg, #1565C0, #1976D2);
    color: white; border-radius: 12px; padding: 20px 24px; margin-bottom: 20px;
}
.company-header h2 { color: white; margin: 0; font-size: 1.6rem; }
.company-header p  { color: #BBDEFB; margin: 4px 0 0 0; font-size: 0.9rem; }

/* Simulated data notice */
.sim-notice {
    background: #FFF8E1; border-left: 4px solid #F9A825;
    padding: 8px 14px; border-radius: 4px; font-size: 0.82rem; color: #5D4037;
}
</style>
""", unsafe_allow_html=True)

# -- Sidebar navigation --------------------------------------------------------
with st.sidebar:
    st.markdown("##  Nifty 100")
    st.markdown("**Financial Intelligence Platform**")
    st.markdown("---")

    page = st.radio(
        "Navigate",
        options=[
            "  Home",
            "  Company Profile",
            "  Screener",
            "  Peer Comparison",
            "  Trend Analysis",
            "  Sector Analysis",
            "  Capital Allocation",
            "  Annual Reports",
        ],
        label_visibility="collapsed",
    )
    st.markdown("---")
    st.caption("v1.0 . 92 Companies . 50+ KPIs")
    st.caption("All values in INR Crore unless stated")

# -- Route to pages ------------------------------------------------------------
pages_dir = Path(__file__).parent / "pages"

if "Home" in page:
    exec(open(pages_dir / "01_home.py").read())
elif "Company Profile" in page:
    exec(open(pages_dir / "02_profile.py").read())
elif "Screener" in page:
    exec(open(pages_dir / "03_screener.py").read())
elif "Peer" in page:
    exec(open(pages_dir / "04_peers.py").read())
elif "Trend" in page:
    exec(open(pages_dir / "05_trends.py").read())
elif "Sector" in page:
    exec(open(pages_dir / "06_sectors.py").read())
elif "Capital" in page:
    exec(open(pages_dir / "07_capital.py").read())
elif "Annual" in page:
    exec(open(pages_dir / "08_reports.py").read())
