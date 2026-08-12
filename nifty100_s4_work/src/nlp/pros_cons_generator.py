"""
src/nlp/pros_cons_generator.py
Day 30 -- Auto Pros/Cons Generator.
12 pro + 12 con rules. Only entries with confidence > 60 included.
Guarantees >=1 pro AND >=1 con for every company.
Usage: python src/nlp/pros_cons_generator.py
"""

import logging, os, sqlite3, sys
from pathlib import Path
from typing import Optional
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"),
                    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s")
logger = logging.getLogger(__name__)

DB_PATH    = os.getenv("DB_PATH",    "data/nifty100.db")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "output")
CONFIDENCE_THRESHOLD = 60.0
FINANCIAL_SECTORS = {"Financials"}


def _n(val) -> Optional[float]:
    try:
        v = float(val)
        return None if np.isnan(v) else v
    except (TypeError, ValueError):
        return None


def _consec_pos(series: pd.Series, n: int) -> bool:
    vals = pd.to_numeric(series, errors="coerce").dropna().tolist()
    return len(vals) >= n and all(v > 0 for v in vals[-n:])


def _consec_neg(series: pd.Series, n: int) -> bool:
    vals = pd.to_numeric(series, errors="coerce").dropna().tolist()
    return len(vals) >= n and all(v < 0 for v in vals[-n:])


def _mono_up(series: pd.Series, n: int) -> bool:
    vals = pd.to_numeric(series, errors="coerce").dropna().tolist()
    if len(vals) < n: return False
    t = vals[-n:]
    return all(t[i] < t[i+1] for i in range(len(t)-1))


def _mono_dn(series: pd.Series, n: int) -> bool:
    vals = pd.to_numeric(series, errors="coerce").dropna().tolist()
    if len(vals) < n: return False
    t = vals[-n:]
    return all(t[i] > t[i+1] for i in range(len(t)-1))


def evaluate(cid, sector, latest, fr_hist, pl_hist, bs_hist) -> list[dict]:
    results = []
    is_fin  = sector in FINANCIAL_SECTORS

    roe   = _n(latest.get("return_on_equity_pct"))
    roce  = _n(latest.get("return_on_capital_pct"))
    opm   = _n(latest.get("operating_profit_margin_pct"))
    de    = _n(latest.get("debt_to_equity"))
    icr   = _n(latest.get("interest_coverage"))
    icrl  = str(latest.get("icr_label",""))
    fcf   = _n(latest.get("free_cash_flow_cr"))
    rc5   = _n(latest.get("revenue_cagr_5yr"))
    pc5   = _n(latest.get("pat_cagr_5yr"))
    ec5   = _n(latest.get("eps_cagr_5yr"))
    nd    = _n(latest.get("net_debt_cr"))
    div   = _n(latest.get("dividend_payout_ratio_pct"))
    score = _n(latest.get("composite_quality_score"))

    roe_h = pd.to_numeric(fr_hist.get("return_on_equity_pct",    pd.Series(dtype=float)), errors="coerce")
    fcf_h = pd.to_numeric(fr_hist.get("free_cash_flow_cr",       pd.Series(dtype=float)), errors="coerce")
    de_h  = pd.to_numeric(fr_hist.get("debt_to_equity",          pd.Series(dtype=float)), errors="coerce")
    opm_h = pd.to_numeric(fr_hist.get("operating_profit_margin_pct", pd.Series(dtype=float)), errors="coerce")
    eps_h = pd.to_numeric(fr_hist.get("earnings_per_share",       pd.Series(dtype=float)), errors="coerce")
    np_h  = pd.to_numeric(pl_hist.get("net_profit", pd.Series(dtype=float)), errors="coerce") if not pl_hist.empty else pd.Series(dtype=float)
    rev_h = pd.to_numeric(pl_hist.get("sales",      pd.Series(dtype=float)), errors="coerce") if not pl_hist.empty else pd.Series(dtype=float)
    bor_h = pd.to_numeric(bs_hist.get("borrowings",  pd.Series(dtype=float)), errors="coerce") if not bs_hist.empty else pd.Series(dtype=float)
    ta_h  = pd.to_numeric(bs_hist.get("total_assets",pd.Series(dtype=float)), errors="coerce") if not bs_hist.empty else pd.Series(dtype=float)

    def emit(rule_id, typ, text, conf):
        if conf >= CONFIDENCE_THRESHOLD:
            results.append({"company_id": cid, "type": typ, "rule_id": rule_id,
                            "text": text, "confidence_pct": round(min(conf,100),1)})

    # -- PRO RULES ------------------------------------------------
    if (roe_h > 20).sum() >= 3 and roe and roe > 20:
        emit("PRO-01","pro","Consistently high return on equity above 20% demonstrates exceptional capital efficiency.",
             min(70+(roe-20)*1.5, 95))
    if _consec_pos(fcf_h, 5):
        emit("PRO-02","pro","Strong free cash flow generation over 5 consecutive years signals healthy business fundamentals.", 88)
    if de is not None and de == 0:
        emit("PRO-03","pro","Debt-free balance sheet provides financial flexibility and eliminates interest burden.", 95)
    if rc5 and rc5 > 15:
        emit("PRO-04","pro",f"Revenue growing at {rc5:.1f}% CAGR over 5 years reflects strong business momentum.",
             min(70+(rc5-15)*2, 95))
    if opm and opm > 25:
        emit("PRO-05","pro",f"Operating profit margin of {opm:.1f}% indicates strong pricing power and cost discipline.",
             min(70+(opm-25)*1.2, 92))
    if pc5 and pc5 > 20:
        emit("PRO-06","pro",f"Net profit compounding at {pc5:.1f}% over 5 years creates significant shareholder value.",
             min(72+(pc5-20)*1.5, 95))
    if icrl == "Debt Free" or (icr and icr > 10):
        emit("PRO-07","pro","Very high interest coverage ratio reflects negligible financial stress from debt servicing.", 90)
    if div and div > 0 and fcf and fcf > 0:
        emit("PRO-08","pro","Positive free cash flow backing dividend payments signals sustainable shareholder returns.", 75)
    if ec5 and ec5 > 15:
        emit("PRO-09","pro",f"Earnings per share growing at {ec5:.1f}% CAGR indicates strong earnings quality and compounding.",
             min(70+(ec5-15)*1.5, 93))
    if _mono_up(roe_h, 3):
        emit("PRO-10","pro","Return on equity improving for 3 consecutive years shows strengthening business quality.", 82)
    if rc5 and pc5 and pc5 > rc5 > 0:
        emit("PRO-11","pro","Profits growing faster than revenue shows improving operating leverage and scale benefits.", 78)
    if _mono_up(ta_h, 3) and _mono_dn(bor_h, 3):
        emit("PRO-12","pro","Growing asset base funded by internal accruals while reducing debt reflects self-sustaining growth.", 85)

    # -- CON RULES ------------------------------------------------
    if de and de > 2.0 and not is_fin:
        emit("CON-01","con",f"Debt-to-equity ratio of {de:.1f}x is elevated for a non-financial company and warrants monitoring.",
             min(70+(de-2)*5, 95))
    if _consec_neg(fcf_h, 3):
        emit("CON-02","con","Free cash flow negative for 3 consecutive years raises concern about cash generation quality.", 88)
    if _mono_dn(opm_h, 3):
        emit("CON-03","con","Operating margins declining for 3 consecutive years suggest pricing or cost pressure.", 83)
    if len(np_h) > 0 and _n(np_h.iloc[-1]) is not None and _n(np_h.iloc[-1]) < 0:
        emit("CON-04","con","Company reported a net loss in the most recent financial year.", 92)
    if _mono_dn(rev_h, 2):
        emit("CON-05","con","Revenue contraction over 2 consecutive years indicates demand weakness or market share loss.", 85)
    if icr and icr < 1.5 and icrl != "Debt Free":
        emit("CON-06","con",f"Interest coverage ratio of {icr:.1f}x is below 1.5x -- at risk of not meeting debt obligations.",
             max(90-icr*10, 72))
    if div and div > 100:
        emit("CON-07","con",f"Dividend payout of {div:.0f}% means the company is paying dividends from reserves -- unsustainable.", 88)
    if _mono_up(de_h, 3) and de and de > 0.5:
        emit("CON-08","con","Rising debt-to-equity ratio over 3 years suggests increasing financial leverage risk.", 80)
    if _mono_dn(eps_h, 3):
        emit("CON-09","con","Earnings per share declining for 3 consecutive years reflects deteriorating profitability.", 85)
    if roce and roce < 10:
        emit("CON-10","con",f"Return on capital employed of {roce:.1f}% is below 10% -- insufficient returns on invested capital.",
             min(80+(10-roce)*2, 92))
    if nd and nd > 0 and opm and opm > 0:
        ebitda_proxy = abs(opm) * 500
        if ebitda_proxy > 0 and nd / ebitda_proxy > 3:
            emit("CON-11","con","Net debt exceeding 3x EBITDA is a high leverage ratio and limits financial flexibility.", 82)
    if rc5 and 0 < rc5 < 5:
        emit("CON-12","con",f"Revenue growing at only {rc5:.1f}% CAGR over 5 years lags inflation and suggests limited momentum.", 75)

    # Guarantee fallbacks
    if not any(r["type"]=="pro" for r in results):
        results.append({"company_id":cid,"type":"pro","rule_id":"PRO-FB",
                        "text":f"Composite quality score of {score or 0:.1f}/100 indicates fundamental business viability.",
                        "confidence_pct":62.0})
    if not any(r["type"]=="con" for r in results):
        results.append({"company_id":cid,"type":"con","rule_id":"CON-FB",
                        "text":"Limited historical data available -- thorough fundamental analysis recommended before investment.",
                        "confidence_pct":62.0})
    return results


def run_pros_cons_generator() -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    companies = pd.read_sql("SELECT id AS company_id FROM companies", conn)
    sectors   = dict(zip(*pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn).values.T))
    fr_all    = pd.read_sql("SELECT * FROM financial_ratios ORDER BY company_id, year", conn)
    pl_all    = pd.read_sql("SELECT company_id,year,sales,net_profit,operating_profit,dividend_payout FROM profitandloss ORDER BY company_id,year", conn)
    bs_all    = pd.read_sql("SELECT company_id,year,borrowings,total_assets FROM balancesheet ORDER BY company_id,year", conn)

    all_results = []
    for cid in companies["company_id"].tolist():
        fr_h = fr_all[fr_all["company_id"]==cid].sort_values("year").reset_index(drop=True)
        pl_h = pl_all[pl_all["company_id"]==cid].sort_values("year").reset_index(drop=True)
        bs_h = bs_all[bs_all["company_id"]==cid].sort_values("year").reset_index(drop=True)
        if fr_h.empty:
            # no ratio data -- add fallback directly
            all_results += [
                {"company_id":cid,"type":"pro","rule_id":"PRO-FB",
                 "text":"Company is part of the Nifty 100 index, indicating significant market presence.",
                 "confidence_pct":62.0},
                {"company_id":cid,"type":"con","rule_id":"CON-FB",
                 "text":"Insufficient financial data for comprehensive ratio-based analysis.",
                 "confidence_pct":62.0},
            ]
            continue
        all_results.extend(evaluate(cid, sectors.get(cid,""), fr_h.iloc[-1], fr_h, pl_h, bs_h))

    df = pd.DataFrame(all_results)
    df.to_csv(f"{OUTPUT_DIR}/pros_cons_generated.csv", index=False)

    pros_cos = df[df["type"]=="pro"]["company_id"].nunique()
    cons_cos = df[df["type"]=="con"]["company_id"].nunique()
    logger.info("Pros/Cons: %d entries | pro cos: %d/92 | con cos: %d/92",
                len(df), pros_cos, cons_cos)
    conn.close()

    # Load into SQLite for tearsheet use
    conn2 = sqlite3.connect(DB_PATH)
    df.to_sql("pros_cons_generated", conn2, if_exists="replace", index=False)
    conn2.commit(); conn2.close()
    return df


if __name__ == "__main__":
    run_pros_cons_generator()
