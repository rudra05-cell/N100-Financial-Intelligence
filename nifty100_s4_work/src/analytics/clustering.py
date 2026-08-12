"""
src/analytics/clustering.py
Day 36-37 -- KMeans Clustering + Statistical Analysis.
5 clusters, elbow plot, correlation heatmap, outlier detection, portfolio stats.
Usage: python src/analytics/clustering.py
"""
import logging, os, sqlite3, sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"),
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s")
logger = logging.getLogger(__name__)

DB_PATH    = os.getenv("DB_PATH",   "data/nifty100.db")
OUTPUT_DIR = os.getenv("OUTPUT_DIR","output")
REPORTS    = "reports"
Path(OUTPUT_DIR).mkdir(exist_ok=True)
Path(REPORTS).mkdir(exist_ok=True)

FEATURES = ["return_on_equity_pct","debt_to_equity","revenue_cagr_5yr",
            "fcf_cagr_5yr","operating_profit_margin_pct"]

CLUSTER_NAMES = {
    0: "High-Quality Compounders",
    1: "Defensive Dividend Payers",
    2: "Value Cyclicals",
    3: "Distressed / Turnaround",
    4: "Emerging Growth",
}

STATS_METRICS = ["return_on_equity_pct","return_on_capital_pct","net_profit_margin_pct",
                 "debt_to_equity","revenue_cagr_5yr","pat_cagr_5yr","eps_cagr_5yr",
                 "free_cash_flow_cr","asset_turnover","composite_quality_score"]


def load_latest_ratios(conn) -> pd.DataFrame:
    return pd.read_sql("""
        SELECT fr.*, s.broad_sector
        FROM financial_ratios fr
        INNER JOIN (SELECT company_id, MAX(year) mx FROM financial_ratios GROUP BY company_id)
        lyr ON fr.company_id=lyr.company_id AND fr.year=lyr.mx
        LEFT JOIN sectors s ON fr.company_id=s.company_id
    """, conn)


def impute_with_sector_median(df: pd.DataFrame, features: list) -> pd.DataFrame:
    """Replace NaN with sector median; fallback to global median."""
    out = df.copy()
    for feat in features:
        out[feat] = pd.to_numeric(out[feat], errors="coerce")
        for sector, grp in out.groupby("broad_sector"):
            med = grp[feat].median()
            mask = (out["broad_sector"]==sector) & (out[feat].isna())
            out.loc[mask, feat] = med
        out[feat].fillna(out[feat].median(), inplace=True)
    return out


def run_clustering(df: pd.DataFrame) -> pd.DataFrame:
    """Run KMeans with k=5. Returns df with cluster_id and cluster_name."""
    data = df[FEATURES].copy()
    scaler = StandardScaler()
    X = scaler.fit_transform(data)

    # Elbow plot
    inertias = []
    k_range  = range(2, 11)
    for k in k_range:
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        km.fit(X)
        inertias.append(km.inertia_)

    fig, ax = plt.subplots(figsize=(7,4))
    ax.plot(list(k_range), inertias, "o-", color="#1565C0", lw=2, markersize=7)
    ax.axvline(5, color="#C62828", ls="--", lw=1.5, label="k=5 (chosen)")
    ax.set_xlabel("Number of Clusters (k)", fontsize=11)
    ax.set_ylabel("Inertia (Within-Cluster Sum of Squares)", fontsize=11)
    ax.set_title("KMeans Elbow Plot -- Nifty 100 Financial Profiles", fontsize=12, fontweight="bold")
    ax.legend(fontsize=10); ax.grid(ls="--", alpha=0.4)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(f"{REPORTS}/elbow_plot.png", dpi=130, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    logger.info("Elbow plot saved -> reports/elbow_plot.png")

    # Final clustering with k=5
    km5 = KMeans(n_clusters=5, random_state=42, n_init=10)
    km5.fit(X)
    df = df.copy()
    df["cluster_id"]   = km5.labels_

    # Assign descriptive names based on cluster profile
    centroids = pd.DataFrame(scaler.inverse_transform(km5.cluster_centers_), columns=FEATURES)
    # Sort by ROE descending to assign meaningful names
    order = centroids["return_on_equity_pct"].rank(ascending=False).astype(int).to_dict()
    name_map = {}
    sorted_by_roe = centroids["return_on_equity_pct"].sort_values(ascending=False)
    for rank, (idx, _) in enumerate(sorted_by_roe.items()):
        if rank == 0: name_map[idx] = "High-Quality Compounders"
        elif rank == 1: name_map[idx] = "Defensive Dividend Payers"
        elif rank == 2: name_map[idx] = "Value Cyclicals"
        elif rank == 3: name_map[idx] = "Emerging Growth"
        else: name_map[idx] = "Distressed / Turnaround"

    df["cluster_name"] = df["cluster_id"].map(name_map)

    # Distance from centroid
    dist = np.sqrt(((X - km5.cluster_centers_[km5.labels_])**2).sum(axis=1))
    df["distance_from_centroid"] = dist.round(4)

    logger.info("KMeans k=5 complete. Cluster distribution:")
    for cname, cnt in df["cluster_name"].value_counts().items():
        logger.info("  %-35s %d companies", cname, cnt)

    return df


def correlation_heatmap(df: pd.DataFrame):
    cols = [c for c in STATS_METRICS if c in df.columns]
    corr = df[cols].apply(pd.to_numeric, errors="coerce").corr()
    fig, ax = plt.subplots(figsize=(12,9))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdBu_r", center=0,
                square=True, linewidths=0.5, ax=ax,
                annot_kws={"size": 8},
                cbar_kws={"shrink": 0.8})
    ax.set_title("Pearson Correlation Matrix -- 10 Core KPIs (Nifty 100 Latest Year)",
                 fontsize=12, fontweight="bold", pad=15)
    ax.set_xticklabels([c.replace("_pct","").replace("_"," ")[:14] for c in cols],
                       rotation=45, ha="right", fontsize=8)
    ax.set_yticklabels([c.replace("_pct","").replace("_"," ")[:14] for c in cols],
                       rotation=0, fontsize=8)
    fig.tight_layout()
    fig.savefig(f"{REPORTS}/correlation_heatmap.png", dpi=130, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    logger.info("Correlation heatmap saved -> reports/correlation_heatmap.png")


def outlier_detection(df: pd.DataFrame) -> pd.DataFrame:
    """Z-score per metric per sector. Flag |Z| > 3."""
    records = []
    for col in STATS_METRICS:
        if col not in df.columns: continue
        df[col] = pd.to_numeric(df[col], errors="coerce")
        for sector, grp in df.groupby("broad_sector"):
            mean = grp[col].mean(); std = grp[col].std()
            if std == 0 or pd.isna(std): continue
            for _, row in grp.iterrows():
                v = row[col]
                if pd.isna(v): continue
                z = (v - mean) / std
                if abs(z) > 3:
                    records.append({"company_id":row["company_id"],"metric":col,
                                    "value":round(v,2),"z_score":round(z,2),
                                    "sector":sector,"sector_mean":round(mean,2),
                                    "sector_std":round(std,2)})
    out = pd.DataFrame(records)
    out.to_csv(f"{OUTPUT_DIR}/outlier_report.csv", index=False)
    logger.info("Outlier report: %d outliers (|Z|>3) -> output/outlier_report.csv", len(out))
    return out


def portfolio_stats(df: pd.DataFrame) -> pd.DataFrame:
    """P10-P90 + mean + std for all KPIs."""
    records = []
    for col in STATS_METRICS:
        if col not in df.columns: continue
        vals = pd.to_numeric(df[col], errors="coerce").dropna()
        if vals.empty: continue
        records.append({"metric": col,
            "P10": round(vals.quantile(0.10),2), "P25": round(vals.quantile(0.25),2),
            "P50": round(vals.quantile(0.50),2), "P75": round(vals.quantile(0.75),2),
            "P90": round(vals.quantile(0.90),2),
            "Mean": round(vals.mean(),2), "Std": round(vals.std(),2)})
    out = pd.DataFrame(records)
    out.to_csv(f"{OUTPUT_DIR}/portfolio_stats.csv", index=False)
    logger.info("Portfolio stats saved -> output/portfolio_stats.csv")
    return out


def run_clustering_pipeline():
    conn = sqlite3.connect(DB_PATH)
    df   = load_latest_ratios(conn)
    conn.close()

    # Add fcf_cagr_5yr proxy if missing
    if "fcf_cagr_5yr" not in df.columns:
        df["fcf_cagr_5yr"] = df.get("free_cash_flow_cr", 0)

    df = impute_with_sector_median(df, FEATURES)
    df = run_clustering(df)

    out = df[["company_id","cluster_id","cluster_name","distance_from_centroid"]].copy()
    out.to_csv(f"{OUTPUT_DIR}/cluster_labels.csv", index=False)
    logger.info("cluster_labels.csv: %d companies -> output/cluster_labels.csv", len(out))

    correlation_heatmap(df)
    outlier_detection(df)
    portfolio_stats(df)

    conn2 = sqlite3.connect(DB_PATH)
    out.to_sql("cluster_labels", conn2, if_exists="replace", index=False)
    conn2.commit(); conn2.close()
    logger.info("cluster_labels table written to DB")
    return out


if __name__ == "__main__":
    run_clustering_pipeline()
