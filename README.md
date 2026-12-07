# Bluestock Fintech — Mutual Fund Analytics Platform

Capstone project built during my Data Analyst Internship at **Bluestock Fintech Pvt. Ltd.** (June 2026).

This project ingests AMFI India, NSE/BSE, and live NAV data (`mfapi.in`) through an automated Python ETL pipeline into a normalized SQLite database, computes risk-return metrics across 40 mutual fund schemes, and presents the findings through both an interactive **Streamlit** app and a **Power BI** dashboard.

---

## Project Goals

| # | Goal | Deliverable |
|---|---|---|
| O1 | Automate raw AMFI & live NAV ingestion | Python ingestion, ETL & scheduling scripts |
| O2 | Structure data for analytical querying | Normalized star schema in SQLite (`bluestock_mf.db`) |
| O3 | Explore fund, AUM, and SIP trends | 5 Jupyter notebooks + automated chart generation |
| O4 | Compute risk-adjusted performance | Sharpe, Sortino, Alpha, Beta, VaR, CVaR |
| O5 | Build interactive reporting dashboards | Streamlit web app (`app.py`) & Power BI (`mutualfund.pbix`) |
| O6 | Analyze investor behavior | Demographic, city-tier & SIP continuity insights |
| O7 | Compare against market benchmarks | Nifty 50, Nifty 100, Midcap & BSE index tracking |
| O8 | Automate reporting & documentation | HTML/email reports, PDF report, presentation & demo videos |

---

## Project Structure

```text
MutualFundAnalytics/
├── data/
│   ├── raw/                     # Original AMFI/market CSVs & live NAV snapshots
│   ├── processed/               # Cleaned and merged CSVs
│   └── db/                      # bluestock_mf.db (SQLite) — ignored by Git
├── notebooks/
│   ├── 01_data_ingestion.ipynb
│   ├── 02_data_cleaning.ipynb
│   ├── 03_eda_analysis.ipynb
│   ├── 04_performance_analytics.ipynb
│   └── 05_advanced_analytics.ipynb
├── scripts/
│   ├── data_ingestion.py        # Load raw CSVs and run quality checks
│   ├── live_nav_fetch.py        # Fetch live NAV data from mfapi.in
│   ├── etl_pipeline.py          # Clean data and load into SQLite
│   ├── compute_metrics.py       # Calculate Sharpe, Sortino, Alpha, Beta, VaR
│   ├── recommender.py           # Fund recommendation, cohort & SIP gap analysis
│   ├── generate_charts.py       # Generate static summary charts
│   ├── run_pipeline.py          # End-to-end pipeline runner
│   ├── schedule_etl.py          # Automated ETL scheduler
│   └── email_report.py          # Automated report email sender
├── sql/
│   ├── schema.sql               # Database table definitions
│   └── queries.sql              # 10 analytical SQL queries
├── dashboard/
│   ├── app.py                   # Interactive Streamlit dashboard
│   └── mutualfund.pbix          # Power BI report
├── reports/
│   ├── Final_Report.pdf
│   ├── Presentation.pptx
│   └── weekly_report.html
├── PowerBi video.mp4            # Power BI dashboard walkthrough recording
├── Streamlit video.mp4          # Streamlit app walkthrough recording
├── what_i_learned.txt           # Key takeaways from the capstone project
├── requirements.txt
└── README.md
