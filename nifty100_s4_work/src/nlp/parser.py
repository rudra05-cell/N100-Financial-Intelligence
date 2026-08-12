"""
src/nlp/parser.py
Day 29 -- NLP Analysis Text Parser.
Parses text fields in analysis.xlsx using regex.
Cross-validates parsed CAGR against Ratio Engine values.
Usage: python src/nlp/parser.py
"""

import logging, os, re, sqlite3, sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"),
                    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s")
logger = logging.getLogger(__name__)

DB_PATH    = os.getenv("DB_PATH",    "data/nifty100.db")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "output")
Path(OUTPUT_DIR).mkdir(exist_ok=True)

CAGR_RE = re.compile(r"(\d+)\s*[Yy]ears?:?\s*([\d.]+)\s*%", re.IGNORECASE)

FIELD_MAP = {
    "compounded_sales_growth":  "revenue_cagr",
    "compounded_profit_growth": "pat_cagr",
    "stock_price_cagr":         "stock_price_cagr",
    "roe":                      "roe",
}


def parse_cagr_text(raw) -> list[tuple[int, float]]:
    if not raw or str(raw) in ("nan","None",""):
        return []
    return [(int(m.group(1)), float(m.group(2))) for m in CAGR_RE.finditer(str(raw))]


def run_parser():
    conn = sqlite3.connect(DB_PATH)
    analysis = pd.read_sql("SELECT * FROM analysis", conn)

    records, failures = [], []
    for _, row in analysis.iterrows():
        cid = str(row.get("company_id","")).strip().upper()
        for field, metric_type in FIELD_MAP.items():
            raw    = row.get(field, "")
            parsed = parse_cagr_text(raw)
            if parsed:
                for period, value in parsed:
                    records.append({"company_id": cid, "metric_type": metric_type,
                                    "period_years": period, "value_pct": value,
                                    "raw_text": str(raw)[:100]})
            elif raw and str(raw) not in ("nan","None",""):
                failures.append({"company_id": cid, "field": field,
                                 "raw_value": str(raw)[:200], "reason": "No pattern match"})

    parsed_df   = pd.DataFrame(records)
    failures_df = pd.DataFrame(failures)
    parsed_df.to_csv(f"{OUTPUT_DIR}/analysis_parsed.csv",  index=False)
    failures_df.to_csv(f"{OUTPUT_DIR}/parse_failures.csv", index=False)
    logger.info("Parsed: %d entries  |  Failures: %d", len(parsed_df), len(failures_df))

    # Cross-validate against Ratio Engine
    if not parsed_df.empty:
        ratios = pd.read_sql("""
            SELECT company_id, revenue_cagr_5yr, revenue_cagr_10yr,
                   pat_cagr_5yr, pat_cagr_10yr
            FROM financial_ratios fr
            INNER JOIN (SELECT company_id cid, MAX(year) mx FROM financial_ratios GROUP BY company_id)
            lyr ON fr.company_id=lyr.cid AND fr.year=lyr.mx""", conn)
        col_map = {("revenue_cagr",5):"revenue_cagr_5yr",("revenue_cagr",10):"revenue_cagr_10yr",
                   ("pat_cagr",5):"pat_cagr_5yr",("pat_cagr",10):"pat_cagr_10yr"}
        divs = []
        for _, row in parsed_df.iterrows():
            col = col_map.get((row["metric_type"], int(row["period_years"])))
            if not col: continue
            co_r = ratios[ratios["company_id"]==row["company_id"]]
            if co_r.empty: continue
            ev = co_r.iloc[0][col]
            if ev is None or pd.isna(ev): continue
            diff = abs(float(row["value_pct"]) - float(ev))
            if diff > 5:
                divs.append({"company_id": row["company_id"], "metric": row["metric_type"],
                             "period_years": row["period_years"], "parsed": row["value_pct"],
                             "engine": round(float(ev),2), "divergence": round(diff,2)})
        if divs:
            pd.DataFrame(divs).to_csv(f"{OUTPUT_DIR}/cagr_cross_validation.csv", index=False)
            logger.info("Cross-validation: %d divergences > 5%% flagged", len(divs))
        else:
            logger.info("Cross-validation: all values within 5%% of engine")

    conn.close()
    return parsed_df


if __name__ == "__main__":
    run_parser()
