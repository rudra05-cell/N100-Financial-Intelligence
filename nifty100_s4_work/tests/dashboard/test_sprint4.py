"""tests/dashboard/test_sprint4.py — Valuation + output file tests"""
import sys; sys.path.insert(0,".")
import os
import pandas as pd
import pytest
from src.analytics.valuation import compute_fcf_yield, compute_pe_flag, compute_5yr_median_pe

class TestFCFYield:
    def test_normal(self):
        assert abs(compute_fcf_yield(50000, 1_400_000) - 3.57) < 0.1
    def test_zero_mktcap(self):
        assert compute_fcf_yield(50000, 0) is None
    def test_negative_fcf(self):
        r = compute_fcf_yield(-5000, 250_000)
        assert r is not None and r < 0

class TestPEFlag:
    def test_caution(self):   assert compute_pe_flag(75.0, 40.0) == "Caution"
    def test_discount(self):  assert compute_pe_flag(25.0, 40.0) == "Discount"
    def test_fair(self):      assert compute_pe_flag(40.0, 40.0) == "Fair"
    def test_none_pe(self):   assert compute_pe_flag(None, 40.0) == "N/A"

class TestOutputFiles:
    def test_valuation_summary_exists(self):
        assert os.path.exists("output/valuation_summary.xlsx")
    def test_valuation_summary_92_rows(self):
        df = pd.read_excel("output/valuation_summary.xlsx", header=2)
        assert len(df) >= 90
    def test_valuation_flags_exists(self):
        assert os.path.exists("output/valuation_flags.csv")
    def test_cluster_labels_92_companies(self):
        df = pd.read_csv("output/cluster_labels.csv")
        assert df["company_id"].nunique() >= 90
        assert df["cluster_id"].between(0,4).all()
    def test_portfolio_stats_exists(self):
        assert os.path.exists("output/portfolio_stats.csv")
    def test_outlier_report_exists(self):
        assert os.path.exists("output/outlier_report.csv")

class TestReportFiles:
    def test_tearsheets_count(self):
        from pathlib import Path
        pdfs = list(Path("reports/tearsheets").glob("*_tearsheet.pdf"))
        assert len(pdfs) >= 85
    def test_tearsheets_min_size(self):
        from pathlib import Path
        for p in list(Path("reports/tearsheets").glob("*_tearsheet.pdf"))[:5]:
            assert p.stat().st_size >= 30_000
    def test_sector_reports_exist(self):
        from pathlib import Path
        pdfs = list(Path("reports/sector").glob("*.pdf"))
        assert len(pdfs) >= 8
    def test_portfolio_summary_exists(self):
        assert os.path.exists("reports/portfolio/portfolio_summary.pdf")
    def test_elbow_plot_exists(self):
        assert os.path.exists("reports/elbow_plot.png")
    def test_correlation_heatmap_exists(self):
        assert os.path.exists("reports/correlation_heatmap.png")
