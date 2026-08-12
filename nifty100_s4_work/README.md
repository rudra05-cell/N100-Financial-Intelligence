# Nifty 100 Financial Intelligence Platform

Production-grade fundamental analysis engine for 92 Nifty 100 companies.
ETL · 50+ KPIs · Screener · Peer Comparison · Dashboard · REST API · PDF Reports

**Tests: 209 passing | Sprints: 6/6 Complete | Acceptance Gates: 20/20 PASSED**

---

## Quick Start (Windows)

### Step 1 — Install dependencies
```
python -m pip install -r requirements.txt
```

### Step 2 — Place your Excel files
```
data\raw\
    companies.xlsx
    profitandloss.xlsx
    balancesheet.xlsx
    cashflow.xlsx
    analysis.xlsx
    documents.xlsx
    prosandcons.xlsx

data\supporting\
    sectors.xlsx
    stock_prices.xlsx
    market_cap.xlsx
    financial_ratios.xlsx
    peer_groups.xlsx
```

### Step 3 — Build the platform (run ONCE)
```
python run_all.py --build
```

### Step 4 — Launch dashboard
```
python run_all.py --dashboard
```
Open browser at **http://localhost:8501**

### Step 5 — Launch REST API
```
python run_all.py --api
```
Open browser at **http://localhost:8000/docs**

### Step 6 — Run tests
```
python run_all.py --test
```
Expected: **209 tests, 0 failures**

### Step 7 — Generate PDF reports (optional, ~10 minutes)
```
python run_all.py --report
```

---

## All Commands

| Command | What it does |
|---------|-------------|
| `python run_all.py --build` | Full pipeline: ETL + KPIs + Peer + Screener + NLP + Clustering |
| `python run_all.py --dashboard` | Streamlit dashboard on http://localhost:8501 |
| `python run_all.py --api` | FastAPI server on http://localhost:8000/docs |
| `python run_all.py --test` | 209 unit tests -> reports/pytest_report.html |
| `python run_all.py --report` | 91 tearsheets + 10 sector PDFs + portfolio PDF |
| `python src\etl\loader.py` | ETL only |
| `python src\analytics\run_ratios.py` | Ratio engine only |

---

## 8-Screen Dashboard

| Screen | What It Shows |
|--------|---------------|
| Home | Universe KPIs, sector donut, quality distribution |
| Company Profile | 10yr charts, ROE/ROCE, cash flow, pros/cons |
| Screener | 10 sliders, 6 presets, live results, CSV download |
| Peer Comparison | Radar chart + percentile bar chart |
| Trend Analysis | Multi-metric overlay with YoY % annotations |
| Sector Analysis | Bubble chart + sector KPI bars |
| Capital Allocation | Treemap of 8 allocation patterns |
| Annual Reports | BSE PDF links with availability badges |

---

## REST API (16 Endpoints)

Base: `http://localhost:8000/api/v1` | Docs: `http://localhost:8000/docs`

```
GET /health
GET /companies
GET /companies/{ticker}
GET /companies/{ticker}/pl
GET /companies/{ticker}/bs
GET /companies/{ticker}/cashflow
GET /companies/{ticker}/ratios
GET /companies/{ticker}/tearsheet
GET /companies/{ticker}/peers/compare
GET /companies/{ticker}/documents
GET /screener?min_roe=15&max_de=1&sector=IT
GET /sectors
GET /sectors/{sector}/companies
GET /peers/{group_name}
GET /market-cap/{ticker}
GET /portfolio/stats
```

---

## Project Numbers

| Metric | Value |
|--------|-------|
| Companies | 92 |
| KPIs computed | 50+ |
| Years of history | 10-13 per company |
| Database tables | 14 |
| Unit tests | 209 (0 failures) |
| Dashboard screens | 8 |
| API endpoints | 16 |
| Company tearsheets | 91 PDFs |
| Sector PDFs | 10 |
| Radar charts | 55 |
| Acceptance gates | 20/20 PASSED |

---

## Important Rules

- All monetary values in **INR Crore**
- `header=1` for core Excel files (row 0 is metadata)
- Financials sector exempted from D/E filter
- CAGR with negative base year = `TURNAROUND` flag
- Interest = 0 displays `Debt Free`
- Stock price / market cap data is **SIMULATED** (labelled everywhere)

---

**Built by Rudra Pawar | Data Analytics Division | v1.0 | June-July 2026**
