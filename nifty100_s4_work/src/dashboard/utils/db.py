"""
src/dashboard/utils/db.py
Shared cached data loader for all Streamlit dashboard screens.
Every function uses @st.cache_data(ttl=600) -- data is refreshed every 10 minutes.
All monetary values in INR Crore unless stated.
"""

import os
import sqlite3
from pathlib import Path
from typing import Optional

import pandas as pd
import streamlit as st

# Resolve DB path relative to project root
_ROOT = Path(__file__).parent.parent.parent.parent
DB_PATH = str(_ROOT / "data" / "nifty100.db")


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _q(sql: str, params: tuple = ()) -> pd.DataFrame:
    with _conn() as conn:
        return pd.read_sql(sql, conn, params=params)


# ------------------------------------------------------------------------------
# Company master
# ------------------------------------------------------------------------------

@st.cache_data(ttl=600)
def get_companies() -> pd.DataFrame:
    """All 92 companies with sector info."""
    return _q("""
        SELECT c.id, c.company_name, c.about_company, c.website,
               c.face_value, c.book_value, c.roe_percentage, c.roce_percentage,
               s.broad_sector, s.sub_sector, s.market_cap_category
        FROM companies c
        LEFT JOIN sectors s ON c.id = s.company_id
        ORDER BY c.company_name
    """)


@st.cache_data(ttl=600)
def get_company(ticker: str) -> Optional[pd.Series]:
    df = _q("""
        SELECT c.*, s.broad_sector, s.sub_sector, s.index_weight_pct
        FROM companies c
        LEFT JOIN sectors s ON c.id = s.company_id
        WHERE c.id = ?
    """, (ticker.upper(),))
    return df.iloc[0] if len(df) > 0 else None


# ------------------------------------------------------------------------------
# Financial Ratios
# ------------------------------------------------------------------------------

@st.cache_data(ttl=600)
def get_ratios(ticker: str) -> pd.DataFrame:
    """All computed KPIs for a company, sorted by year."""
    return _q("""
        SELECT * FROM financial_ratios
        WHERE company_id = ? ORDER BY year
    """, (ticker.upper(),))


@st.cache_data(ttl=600)
def get_latest_ratios() -> pd.DataFrame:
    """Latest-year ratios for all 92 companies -- used by Home and Screener."""
    return _q("""
        SELECT fr.*,
               c.company_name, s.broad_sector, s.sub_sector,
               mc.pe_ratio, mc.pb_ratio, mc.dividend_yield_pct, mc.market_cap_crore
        FROM financial_ratios fr
        INNER JOIN (
            SELECT company_id, MAX(year) AS max_year
            FROM financial_ratios GROUP BY company_id
        ) lyr ON fr.company_id = lyr.company_id AND fr.year = lyr.max_year
        LEFT JOIN companies c ON fr.company_id = c.id
        LEFT JOIN sectors s ON fr.company_id = s.company_id
        LEFT JOIN (
            SELECT mc2.company_id, mc2.pe_ratio, mc2.pb_ratio,
                   mc2.dividend_yield_pct, mc2.market_cap_crore
            FROM market_cap mc2
            INNER JOIN (
                SELECT company_id, MAX(year) AS max_year
                FROM market_cap GROUP BY company_id
            ) lmc ON mc2.company_id = lmc.company_id AND mc2.year = lmc.max_year
        ) mc ON fr.company_id = mc.company_id
        ORDER BY fr.composite_quality_score DESC
    """)


# ------------------------------------------------------------------------------
# Financial statements
# ------------------------------------------------------------------------------

@st.cache_data(ttl=600)
def get_pl(ticker: str) -> pd.DataFrame:
    return _q("""
        SELECT year, sales, expenses, operating_profit, opm_percentage,
               other_income, interest, depreciation, profit_before_tax,
               tax_percentage, net_profit, eps, dividend_payout
        FROM profitandloss WHERE company_id = ? ORDER BY year
    """, (ticker.upper(),))


@st.cache_data(ttl=600)
def get_bs(ticker: str) -> pd.DataFrame:
    return _q("""
        SELECT year, equity_capital, reserves, borrowings, other_liabilities,
               total_liabilities, fixed_assets, cwip, investments,
               other_asset, total_assets
        FROM balancesheet WHERE company_id = ? ORDER BY year
    """, (ticker.upper(),))


@st.cache_data(ttl=600)
def get_cf(ticker: str) -> pd.DataFrame:
    return _q("""
        SELECT year, operating_activity, investing_activity,
               financing_activity, net_cash_flow
        FROM cashflow WHERE company_id = ? ORDER BY year
    """, (ticker.upper(),))


# ------------------------------------------------------------------------------
# Sectors
# ------------------------------------------------------------------------------

@st.cache_data(ttl=600)
def get_sectors() -> pd.DataFrame:
    """Sector summary with company count and median KPIs."""
    return _q("""
        SELECT s.broad_sector,
               COUNT(DISTINCT s.company_id) AS company_count,
               ROUND(AVG(fr.return_on_equity_pct),1)       AS median_roe,
               ROUND(AVG(fr.net_profit_margin_pct),1)      AS median_npm,
               ROUND(AVG(fr.debt_to_equity),2)             AS median_de,
               ROUND(AVG(fr.revenue_cagr_5yr),1)           AS median_rev_cagr,
               ROUND(AVG(fr.composite_quality_score),1)    AS avg_score
        FROM sectors s
        LEFT JOIN (
            SELECT fr2.* FROM financial_ratios fr2
            INNER JOIN (SELECT company_id, MAX(year) mx FROM financial_ratios GROUP BY company_id)
            lyr ON fr2.company_id=lyr.company_id AND fr2.year=lyr.mx
        ) fr ON s.company_id = fr.company_id
        GROUP BY s.broad_sector ORDER BY company_count DESC
    """)


@st.cache_data(ttl=600)
def get_sector_companies(sector: str) -> pd.DataFrame:
    return _q("""
        SELECT fr.company_id, c.company_name, s.sub_sector, s.broad_sector,
               fr.return_on_equity_pct, fr.net_profit_margin_pct,
               fr.debt_to_equity, fr.revenue_cagr_5yr,
               fr.composite_quality_score, fr.free_cash_flow_cr,
               mc.market_cap_crore, mc.pe_ratio,
               pl.sales
        FROM sectors s
        JOIN companies c ON s.company_id = c.id
        JOIN (
            SELECT fr2.* FROM financial_ratios fr2
            INNER JOIN (SELECT company_id, MAX(year) mx FROM financial_ratios GROUP BY company_id)
            lyr ON fr2.company_id=lyr.company_id AND fr2.year=lyr.mx
        ) fr ON s.company_id = fr.company_id
        LEFT JOIN (
            SELECT mc2.* FROM market_cap mc2
            INNER JOIN (SELECT company_id, MAX(year) mx FROM market_cap GROUP BY company_id)
            lmc ON mc2.company_id=lmc.company_id AND mc2.year=lmc.mx
        ) mc ON s.company_id = mc.company_id
        LEFT JOIN (
            SELECT pl2.company_id, pl2.sales FROM profitandloss pl2
            INNER JOIN (SELECT company_id, MAX(year) mx FROM profitandloss GROUP BY company_id)
            lpl ON pl2.company_id=lpl.company_id AND pl2.year=lpl.mx
        ) pl ON s.company_id = pl.company_id
        WHERE s.broad_sector = ?
        ORDER BY fr.composite_quality_score DESC
    """, (sector,))


# ------------------------------------------------------------------------------
# Peers
# ------------------------------------------------------------------------------

@st.cache_data(ttl=600)
def get_peer_groups() -> list[str]:
    df = _q("SELECT DISTINCT peer_group_name FROM peer_percentiles ORDER BY peer_group_name")
    return df["peer_group_name"].tolist()


@st.cache_data(ttl=600)
def get_peer_data(group_name: str) -> pd.DataFrame:
    return _q("""
        SELECT pp.company_id, c.company_name,
               pp.metric, pp.value, pp.percentile_rank,
               pg.is_benchmark
        FROM peer_percentiles pp
        JOIN companies c ON pp.company_id = c.id
        LEFT JOIN (SELECT company_id, peer_group_name, is_benchmark
                   FROM peer_groups_ref
                   WHERE peer_group_name = ?) pg
              ON pp.company_id = pg.company_id
        WHERE pp.peer_group_name = ?
    """, (group_name, group_name))


@st.cache_data(ttl=600)
def get_peer_members(group_name: str) -> pd.DataFrame:
    """Latest ratios for all members of a peer group."""
    return _q("""
        SELECT DISTINCT pp.company_id, c.company_name,
               fr.return_on_equity_pct, fr.return_on_capital_pct,
               fr.net_profit_margin_pct, fr.operating_profit_margin_pct,
               fr.debt_to_equity, fr.interest_coverage, fr.icr_label,
               fr.free_cash_flow_cr, fr.revenue_cagr_5yr, fr.pat_cagr_5yr,
               fr.eps_cagr_5yr, fr.asset_turnover, fr.composite_quality_score,
               fr.capital_allocation_pattern
        FROM peer_percentiles pp
        JOIN companies c ON pp.company_id = c.id
        JOIN (
            SELECT fr2.* FROM financial_ratios fr2
            INNER JOIN (SELECT company_id, MAX(year) mx FROM financial_ratios GROUP BY company_id)
            lyr ON fr2.company_id=lyr.company_id AND fr2.year=lyr.mx
        ) fr ON pp.company_id = fr.company_id
        WHERE pp.peer_group_name = ?
        GROUP BY pp.company_id
        ORDER BY fr.composite_quality_score DESC
    """, (group_name,))


# ------------------------------------------------------------------------------
# Valuation
# ------------------------------------------------------------------------------

@st.cache_data(ttl=600)
def get_valuation(ticker: str) -> pd.DataFrame:
    return _q("""
        SELECT year, market_cap_crore, enterprise_value_crore,
               pe_ratio, pb_ratio, ev_ebitda, dividend_yield_pct
        FROM market_cap WHERE company_id = ? ORDER BY year
    """, (ticker.upper(),))


# ------------------------------------------------------------------------------
# Documents (annual reports)
# ------------------------------------------------------------------------------

@st.cache_data(ttl=600)
def get_documents(ticker: str) -> pd.DataFrame:
    return _q("""
        SELECT Year, Annual_Report FROM documents
        WHERE company_id = ? ORDER BY Year DESC
    """, (ticker.upper(),))


# ------------------------------------------------------------------------------
# Pros & Cons
# ------------------------------------------------------------------------------

@st.cache_data(ttl=600)
def get_pros_cons(ticker: str) -> pd.DataFrame:
    return _q("""
        SELECT pros, cons FROM prosandcons
        WHERE company_id = ? AND (pros IS NOT NULL OR cons IS NOT NULL)
    """, (ticker.upper(),))


# ------------------------------------------------------------------------------
# Capital allocation
# ------------------------------------------------------------------------------

@st.cache_data(ttl=600)
def get_capital_allocation() -> pd.DataFrame:
    return _q("""
        SELECT ca.company_id, c.company_name, s.broad_sector,
               ca.pattern_label, ca.cfo_sign, ca.cfi_sign, ca.cff_sign
        FROM capital_allocation ca
        INNER JOIN (
            SELECT company_id, MAX(year) AS max_year
            FROM capital_allocation GROUP BY company_id
        ) lyr ON ca.company_id = lyr.company_id AND ca.year = lyr.max_year
        JOIN companies c ON ca.company_id = c.id
        LEFT JOIN sectors s ON ca.company_id = s.company_id
        ORDER BY ca.pattern_label
    """)


def fmt(val, decimals: int = 1, suffix: str = "") -> str:
    """Safe formatter -- returns N/A for None/NaN."""
    try:
        if val is None or (isinstance(val, float) and __import__("math").isnan(val)):
            return "N/A"
        return f"{val:.{decimals}f}{suffix}"
    except Exception:
        return "N/A"
