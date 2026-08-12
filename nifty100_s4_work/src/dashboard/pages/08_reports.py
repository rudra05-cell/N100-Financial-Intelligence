"""pages/08_reports.py -- Annual Reports Screen"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

import sqlite3
import pandas as pd
import streamlit as st

from dashboard.utils.db import get_companies, get_documents

st.markdown("##  Annual Reports Repository")
st.caption("Direct links to 1,585 BSE-hosted annual report PDFs across 92 companies.")

cos_df  = get_companies()
options = [f"{row['id']} -- {row['company_name']}" for _, row in cos_df.iterrows()]

with st.sidebar:
    st.markdown("### Company Search")
    sel    = st.selectbox("Search company", options, index=0)
    ticker = sel.split(" -- ")[0].strip()

docs    = get_documents(ticker)
co_name = cos_df[cos_df["id"] == ticker]["company_name"].values
co_name = co_name[0] if len(co_name) > 0 else ticker

st.markdown(f"### {co_name}  --  Annual Reports")

if docs.empty:
    st.warning(f"No annual report links found for **{ticker}**.")
    st.stop()

st.markdown(f"**{len(docs)} reports available** (FY{int(docs['Year'].min())} - FY{int(docs['Year'].max())})")
st.markdown("---")

cols = st.columns(3)
for i, (_, row) in enumerate(docs.iterrows()):
    year = int(row["Year"])
    url  = row.get("Annual_Report", "")
    col  = cols[i % 3]
    with col:
        st.markdown(f"**FY {year}**")
        if url and str(url) not in ("nan", "None", ""):
            st.markdown(
                f'<a href="{url}" target="_blank" rel="noopener">'
                f'<button style="background:#1565C0;color:white;border:none;'
                f'padding:6px 14px;border-radius:6px;cursor:pointer;font-size:0.85rem;">'
                f' View PDF</button></a>',
                unsafe_allow_html=True
            )
        else:
            st.markdown('<span class="badge-red">[!] Report unavailable</span>',
                        unsafe_allow_html=True)
        st.markdown("---")

st.markdown("###  Repository Overview")
_ROOT = Path(__file__).parent.parent.parent.parent
conn  = sqlite3.connect(str(_ROOT / "data" / "nifty100.db"))
total        = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
with_url     = conn.execute("SELECT COUNT(*) FROM documents WHERE Annual_Report IS NOT NULL AND Annual_Report != '' AND Annual_Report != 'nan'").fetchone()[0]
companies_with = conn.execute("SELECT COUNT(DISTINCT company_id) FROM documents").fetchone()[0]
conn.close()

r1, r2, r3 = st.columns(3)
r1.metric("Total Report Links", f"{total:,}")
r2.metric("Valid URLs",         f"{with_url:,}")
r3.metric("Companies Covered",  f"{companies_with} / 92")
