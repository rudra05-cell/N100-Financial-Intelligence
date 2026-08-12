"""
tests/screener/test_screener.py
Sprint 3 unit tests — Screener Engine + Peer Comparison.
Run:  pytest tests/screener/test_screener.py -v
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../src/screener"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../src/analytics"))

import numpy as np
import pandas as pd
import pytest
import yaml

from engine import apply_filters, run_preset, load_config, DISPLAY_COLS
from peer import percent_rank, compute_peer_percentiles, INVERT_METRICS


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def sample_ratios() -> pd.DataFrame:
    """6-company sample covering diverse profiles."""
    return pd.DataFrame({
        "company_id":             ["TCS",  "INFY",  "HDFCBANK","HINDUNILVR","TATAMOTORS","ONGC"],
        "company_name":           ["TCS",  "Infosys","HDFC Bank","HUL",       "Tata Motors","ONGC"],
        "broad_sector":           ["Information Technology","Information Technology",    "Financials","Consumer",  "Auto",      "Energy"],
        "return_on_equity_pct":   [50.9,   29.8,    14.3,        20.1,        8.5,         12.0],
        "return_on_capital_pct":  [65.0,   40.0,    10.0,        35.0,        5.0,         15.0],
        "net_profit_margin_pct":  [19.1,   16.4,    24.0,        16.6,        2.0,         8.0],
        "operating_profit_margin_pct": [25.0, 22.0, 55.0,       22.0,        8.0,         18.0],
        "debt_to_equity":         [0.09,   0.09,    6.8,         0.03,        2.1,         0.5],
        "interest_coverage":      [None,   None,    None,        None,        2.5,         8.0],
        "icr_label":              ["Debt Free","Debt Free","Debt Free","Debt Free","Safe","Safe"],
        "free_cash_flow_cr":      [50429,  20117,   35669,       10145,       -5000,       8000],
        "revenue_cagr_5yr":       [10.5,   13.2,    22.0,        9.5,         8.0,         5.0],
        "revenue_cagr_3yr":       [12.0,   14.0,    20.0,        8.0,         15.0,        6.0],
        "pat_cagr_5yr":           [12.0,   10.5,    18.0,        8.5,         25.0,        3.0],
        "eps_cagr_5yr":           [11.0,   10.0,    15.0,        8.0,         22.0,        2.0],
        "asset_turnover":         [1.5,    1.4,     0.08,        1.2,         0.8,         0.5],
        "composite_quality_score":[54.9,   51.5,    39.0,        49.4,        30.0,        35.0],
        "capital_allocation_pattern":["Reinvestor","Reinvestor","Reinvestor","Reinvestor","Mixed","Reinvestor"],
        "pe_ratio":                [28.0,   24.0,    18.0,        55.0,        12.0,        10.0],
        "pb_ratio":                [12.0,   8.0,     3.5,         10.0,        1.5,         1.2],
        "dividend_yield_pct":      [1.5,    2.1,     1.2,         1.8,         0.5,         4.5],
        "market_cap_crore":        [1400000,700000,  1100000,     550000,      250000,      280000],
        "sales":                   [240000, 154000,  284000,      62000,       440000,      160000],
        "dividend_payout":         [45.0,   35.0,    25.0,        90.0,        15.0,        60.0],
    })


@pytest.fixture
def config() -> dict:
    return load_config("config/screener_config.yaml")


# ── percent_rank tests ────────────────────────────────────────────────────────

class TestPercentRank:

    def test_highest_value_gets_rank_one(self):
        s = pd.Series([10.0, 20.0, 30.0, 40.0])
        ranks = percent_rank(s)
        assert ranks.iloc[-1] == pytest.approx(1.0, abs=0.01)

    def test_lowest_value_gets_rank_zero(self):
        s = pd.Series([10.0, 20.0, 30.0, 40.0])
        ranks = percent_rank(s)
        assert ranks.iloc[0] == pytest.approx(0.0, abs=0.01)

    def test_all_ranks_between_zero_and_one(self):
        s = pd.Series([5.0, 15.0, 25.0, 35.0, 45.0])
        ranks = percent_rank(s)
        assert all(0 <= r <= 1 for r in ranks)

    def test_handles_nan_gracefully(self):
        s = pd.Series([10.0, np.nan, 30.0])
        ranks = percent_rank(s)
        assert ranks.notna().sum() == 2

    def test_all_equal_values_midpoint(self):
        s = pd.Series([5.0, 5.0, 5.0])
        ranks = percent_rank(s)
        assert ranks.iloc[0] == pytest.approx(0.5, abs=0.01)


# ── Filter engine tests ───────────────────────────────────────────────────────

class TestFilterEngine:

    def test_roe_min_filter(self, sample_ratios, config):
        filters = {"roe": {"min": 20.0}}
        result  = apply_filters(sample_ratios, filters, config)
        assert all(pd.to_numeric(result["return_on_equity_pct"]) >= 20.0)
        assert "TCS" in result["company_id"].values
        assert "TATAMOTORS" not in result["company_id"].values

    def test_de_max_filter_exempts_financials(self, sample_ratios, config):
        filters = {"de": {"max": 1.0, "de_exempt": True}}
        result  = apply_filters(sample_ratios, filters, config)
        # HDFCBANK (D/E=6.8, Financials) should PASS — exempted
        assert "HDFCBANK" in result["company_id"].values
        # TATAMOTORS (D/E=2.1, Auto) should FAIL
        assert "TATAMOTORS" not in result["company_id"].values

    def test_de_max_filter_non_exempt(self, sample_ratios, config):
        filters = {"de": {"max": 1.0, "de_exempt": False}}
        result  = apply_filters(sample_ratios, filters, config)
        assert "HDFCBANK" not in result["company_id"].values

    def test_icr_debt_free_passes_icr_min(self, sample_ratios, config):
        # TCS has icr_label='Debt Free' — should pass any ICR min
        filters = {"icr": {"min": 5.0}}
        result  = apply_filters(sample_ratios, filters, config)
        assert "TCS" in result["company_id"].values

    def test_fcf_positive_filter(self, sample_ratios, config):
        filters = {"fcf": {"min": 0.0}}
        result  = apply_filters(sample_ratios, filters, config)
        assert "TATAMOTORS" not in result["company_id"].values
        assert "TCS" in result["company_id"].values

    def test_combined_filters(self, sample_ratios, config):
        filters = {
            "roe": {"min": 15.0},
            "de":  {"max": 1.0, "de_exempt": True},
            "fcf": {"min": 0.0},
        }
        result = apply_filters(sample_ratios, filters, config)
        # TCS, INFY, HINDUNILVR should pass; TATAMOTORS, ONGC should not
        passing = result["company_id"].tolist()
        assert "TCS" in passing
        assert "INFY" in passing
        assert "TATAMOTORS" not in passing


# ── Preset tests ──────────────────────────────────────────────────────────────

class TestPresets:

    def test_quality_compounder_returns_dataframe(self, sample_ratios, config):
        result = run_preset(sample_ratios, "quality_compounder", config)
        assert isinstance(result, pd.DataFrame)
        assert len(result) >= 0

    def test_quality_compounder_only_passes_roe_threshold(self, sample_ratios, config):
        result = run_preset(sample_ratios, "quality_compounder", config)
        roe_vals = pd.to_numeric(result["return_on_equity_pct"], errors="coerce")
        assert all(roe_vals >= 15.0)

    def test_debt_free_preset_no_high_de(self, sample_ratios, config):
        result = run_preset(sample_ratios, "debt_free_blue_chip", config)
        if len(result) > 0:
            de_vals = pd.to_numeric(result["debt_to_equity"], errors="coerce")
            assert all(de_vals <= 0.1)

    def test_growth_accelerator_has_rank_col(self, sample_ratios, config):
        result = run_preset(sample_ratios, "growth_accelerator", config)
        assert "rank" in result.columns

    def test_result_is_sorted_by_score(self, sample_ratios, config):
        result = run_preset(sample_ratios, "quality_compounder", config)
        if len(result) > 1:
            scores = pd.to_numeric(result["composite_quality_score"], errors="coerce").dropna()
            assert scores.iloc[0] >= scores.iloc[-1]

    def test_all_6_presets_run_without_error(self, sample_ratios, config):
        for preset_name in config["presets"]:
            result = run_preset(sample_ratios, preset_name, config)
            assert isinstance(result, pd.DataFrame)


# ── Peer percentile tests ─────────────────────────────────────────────────────

class TestPeerPercentiles:

    @pytest.fixture
    def sample_peer_ratios(self) -> pd.DataFrame:
        return pd.DataFrame({
            "company_id":           ["TCS", "INFY", "HCLTECH", "TECHM", "LTIM"],
            "year":                 ["2024-03"] * 5,
            "return_on_equity_pct": [50.9,   29.8,   30.0,      15.0,    28.0],
            "return_on_capital_pct":[65.0,   40.0,   42.0,      20.0,    38.0],
            "net_profit_margin_pct":[19.1,   16.4,   13.0,      8.0,     14.0],
            "debt_to_equity":       [0.09,   0.09,   0.15,      0.2,     0.1],
            "free_cash_flow_cr":    [50429,  20117,  12000,     5000,    8000],
            "pat_cagr_5yr":         [12.0,   10.5,   11.0,      8.0,     15.0],
            "revenue_cagr_5yr":     [10.5,   13.2,   12.0,      9.0,     14.0],
            "eps_cagr_5yr":         [11.0,   10.0,   10.5,      7.0,     13.0],
            "interest_coverage":    [None,   None,   None,      None,    None],
            "asset_turnover":       [1.5,    1.4,    1.3,       1.2,     1.6],
        })

    @pytest.fixture
    def it_peer_group(self) -> pd.DataFrame:
        return pd.DataFrame({
            "peer_group_name": ["IT Services"] * 5,
            "company_id":      ["TCS", "INFY", "HCLTECH", "TECHM", "LTIM"],
            "is_benchmark":    [True, False, False, False, False],
        })

    def test_highest_roe_gets_highest_percentile(self, sample_peer_ratios, it_peer_group):
        result = compute_peer_percentiles(sample_peer_ratios, it_peer_group)
        roe_rows = result[result["metric"] == "return_on_equity_pct"]
        tcs_row  = roe_rows[roe_rows["company_id"] == "TCS"]
        assert tcs_row.iloc[0]["percentile_rank"] == pytest.approx(1.0, abs=0.01)

    def test_lowest_de_gets_highest_percentile_inverted(self, sample_peer_ratios, it_peer_group):
        result    = compute_peer_percentiles(sample_peer_ratios, it_peer_group)
        de_rows   = result[result["metric"] == "debt_to_equity"]
        # TCS has D/E=0.09 (lowest) → should have highest percentile after inversion
        tcs_pctl  = de_rows[de_rows["company_id"] == "TCS"].iloc[0]["percentile_rank"]
        techm_pctl= de_rows[de_rows["company_id"] == "TECHM"].iloc[0]["percentile_rank"]
        assert tcs_pctl > techm_pctl

    def test_percentile_ranks_between_0_and_1(self, sample_peer_ratios, it_peer_group):
        result = compute_peer_percentiles(sample_peer_ratios, it_peer_group)
        valid  = result["percentile_rank"].dropna()
        assert all(0.0 <= v <= 1.0 for v in valid)

    def test_covers_all_11_peer_groups(self):
        """Integration test: full peer engine covers all 11 groups."""
        import sqlite3
        conn = sqlite3.connect("data/nifty100.db")
        pctls = pd.read_sql("SELECT DISTINCT peer_group_name FROM peer_percentiles", conn)
        conn.close()
        assert len(pctls) == 11

    def test_peer_percentiles_table_row_count(self):
        import sqlite3
        conn = sqlite3.connect("data/nifty100.db")
        n = conn.execute("SELECT COUNT(*) FROM peer_percentiles").fetchone()[0]
        conn.close()
        assert n >= 500   # 56 companies × 10 metrics = 560 expected


# ── Integration tests against live DB ────────────────────────────────────────

class TestLiveDB:

    def test_screener_output_file_exists(self):
        assert os.path.exists("output/screener_output.xlsx")

    def test_peer_comparison_file_exists(self):
        assert os.path.exists("output/peer_comparison.xlsx")

    def test_radar_charts_generated(self):
        charts = list(Path("reports/radar_charts").glob("*_radar.png"))
        assert len(charts) >= 40

    def test_quality_compounder_top_result_makes_sense(self):
        """TCS or INFY should be in quality compounder results."""
        import sqlite3, yaml
        conn   = sqlite3.connect("data/nifty100.db")
        config = load_config("config/screener_config.yaml")
        from engine import load_screener_data, run_preset
        df = load_screener_data(conn)
        result = run_preset(df, "quality_compounder", config)
        conn.close()
        it_companies = result[result["broad_sector"] == "Information Technology"]["company_id"].tolist()
        assert len(it_companies) >= 1   # at least one IT company should qualify


from pathlib import Path
