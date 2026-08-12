"""
run_all.py - Master script for the Nifty 100 Financial Intelligence Platform.
Always run from the project root folder (where this file lives).

USAGE:
  python run_all.py --build       Build everything (run ONCE after setup)
  python run_all.py --dashboard   Launch Streamlit on http://localhost:8501
  python run_all.py --api         Launch FastAPI on http://localhost:8000/docs
  python run_all.py --test        Run 209 unit tests
  python run_all.py --report      Generate all PDF reports (~10 min)
"""
import argparse, logging, os, subprocess, sys
from pathlib import Path

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s  %(levelname)-8s  %(message)s")
log = logging.getLogger(__name__)

# Always run from the directory this file is in
ROOT = Path(__file__).parent.resolve()
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))


def py(script, desc, required=True):
    log.info(desc)
    r = subprocess.run([sys.executable, script])
    if r.returncode != 0 and required:
        log.error("FAILED: %s", desc)
        sys.exit(1)
    return r.returncode == 0


def main():
    ap = argparse.ArgumentParser(description="Nifty 100 Platform Master Script")
    ap.add_argument("--build",     action="store_true", help="Full build pipeline")
    ap.add_argument("--dashboard", action="store_true", help="Launch Streamlit dashboard")
    ap.add_argument("--api",       action="store_true", help="Launch FastAPI server")
    ap.add_argument("--test",      action="store_true", help="Run test suite")
    ap.add_argument("--report",    action="store_true", help="Generate all PDFs")
    args = ap.parse_args()

    # ── Dashboard ─────────────────────────────────────────────────────────────
    if args.dashboard:
        log.info("Launching dashboard at http://localhost:8501 ...")
        os.execv(sys.executable, [
            sys.executable, "-m", "streamlit", "run",
            str(ROOT / "src" / "dashboard" / "app.py"),
            "--server.port", "8501",
            "--browser.gatherUsageStats", "false",
        ])

    # ── API ───────────────────────────────────────────────────────────────────
    if args.api:
        log.info("Launching API at http://localhost:8000/docs ...")
        os.execv(sys.executable, [
            sys.executable, "-m", "uvicorn",
            "src.api.main:app",
            "--host", "0.0.0.0", "--port", "8000", "--reload",
        ])

    # ── Tests ─────────────────────────────────────────────────────────────────
    if args.test:
        log.info("Running 209 unit tests ...")
        r = subprocess.run([
            sys.executable, "-m", "pytest", "tests/", "-v",
            "--html=reports/pytest_report.html", "--self-contained-html",
        ])
        log.info("Report saved to reports/pytest_report.html")
        sys.exit(r.returncode)

    # ── PDF Reports ───────────────────────────────────────────────────────────
    if args.report:
        log.info("Generating PDF reports (~10 min) ...")
        py("src/reports/tearsheet.py --all", "Tearsheets (91 PDFs)", required=False)
        py("src/reports/sector_report.py",   "Sector reports (10 PDFs)", required=False)
        py("src/reports/portfolio_report.py","Portfolio summary PDF",   required=False)
        log.info("Done. Check reports/ directory.")
        return

    # ── Full Build (default) ──────────────────────────────────────────────────
    if args.build or not any(vars(args).values()):
        log.info("=" * 55)
        log.info("Nifty 100 Platform -- Full Build")
        log.info("=" * 55)
        steps = [
            ("src/etl/loader.py",                      "Step 1/9: ETL (load 12 datasets -> SQLite)"),
            ("src/analytics/run_ratios.py",             "Step 2/9: Ratio Engine (50+ KPIs)"),
            ("src/analytics/peer.py",                  "Step 3/9: Peer Comparison Engine"),
            ("src/screener/engine.py",                 "Step 4/9: Screener (6 presets)"),
            ("src/analytics/valuation.py",             "Step 5/9: Valuation Module"),
            ("src/nlp/parser.py",                      "Step 6/9: NLP Parser"),
            ("src/nlp/pros_cons_generator.py",         "Step 7/9: Pros/Cons Generator"),
            ("src/analytics/cashflow_intelligence.py", "Step 8/9: Cash Flow Intelligence"),
            ("src/analytics/clustering.py",            "Step 9/9: KMeans Clustering"),
        ]
        for script, desc in steps:
            py(script, desc, required=False)

        log.info("=" * 55)
        log.info("BUILD COMPLETE")
        log.info("=" * 55)
        log.info("Next steps:")
        log.info("  python run_all.py --dashboard   # Streamlit on :8501")
        log.info("  python run_all.py --api         # FastAPI on :8000/docs")
        log.info("  python run_all.py --test        # 209 tests")
        log.info("  python run_all.py --report      # Generate PDFs")


if __name__ == "__main__":
    main()
