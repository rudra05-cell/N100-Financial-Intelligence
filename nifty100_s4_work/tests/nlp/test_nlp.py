"""tests/nlp/test_nlp.py — NLP module tests"""
import sys; sys.path.insert(0,".")
import pandas as pd
import pytest
from src.nlp.parser import parse_cagr_text

def test_parse_standard_format():
    result = parse_cagr_text("10 Years: 21%")
    assert result == [(10, 21.0)]

def test_parse_multiple_periods():
    result = parse_cagr_text("10 Years: 21%  5 Years: 15%  3 Years: 12%")
    assert len(result) == 3
    assert (10, 21.0) in result
    assert (5, 15.0) in result

def test_parse_lowercase_years():
    result = parse_cagr_text("5 years: 18%")
    assert result == [(5, 18.0)]

def test_parse_no_space():
    result = parse_cagr_text("10Years:21%")
    assert len(result) == 1

def test_parse_empty_returns_empty():
    assert parse_cagr_text("") == []
    assert parse_cagr_text(None) == []
    assert parse_cagr_text("nan") == []

def test_pros_cons_csv_exists():
    import os
    assert os.path.exists("output/pros_cons_generated.csv")

def test_pros_cons_all_92_companies():
    df = pd.read_csv("output/pros_cons_generated.csv")
    pros = df[df["type"]=="pro"]["company_id"].nunique()
    cons = df[df["type"]=="con"]["company_id"].nunique()
    assert pros == 92, f"Expected 92 companies with pros, got {pros}"
    assert cons == 92, f"Expected 92 companies with cons, got {cons}"

def test_pros_cons_confidence_above_threshold():
    df = pd.read_csv("output/pros_cons_generated.csv")
    assert (df["confidence_pct"] >= 60).all()

def test_analysis_parsed_csv_exists():
    import os
    assert os.path.exists("output/analysis_parsed.csv")

def test_cashflow_intelligence_exists():
    import os
    assert os.path.exists("output/cashflow_intelligence.xlsx")
    df = pd.read_excel("output/cashflow_intelligence.xlsx", header=1)
    assert len(df) >= 85
