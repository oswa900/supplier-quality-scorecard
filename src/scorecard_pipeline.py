"""Supplier Quality Scorecard ETL & KPI computation in SQL and pandas."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CSV_PATH = DATA_DIR / "iqc_inspections.csv"
DB_PATH = DATA_DIR / "supplier_quality.db"


def _score_to_grade(score: float) -> str:
    """Map composite supplier score (0-100) to A/B/C grade."""
    if score >= 90.0:
        return "A"
    if score >= 75.0:
        return "B"
    return "C"


def _compute_composite_score(ppm: float, otd_pct: float, lar_pct: float) -> float:
    """Calculate weighted composite score: 50% PPM, 30% OTD, 20% LAR.

    PPM score scales linearly from 100 at 0 PPM down to 0 at >=10,000 PPM.
    """
    ppm_score = max(0.0, 100.0 - (ppm / 100.0))
    return round(0.50 * ppm_score + 0.30 * otd_pct + 0.20 * lar_pct, 2)


def build_database(csv_path: Path = CSV_PATH, db_path: Path = DB_PATH) -> Path:
    """Load IQC CSV data into a normalized SQLite database."""
    df = pd.read_csv(csv_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        df.to_sql("iqc_lots", conn, if_exists="replace", index=False)
    return db_path


def load_lots_from_db(db_path: Path = DB_PATH) -> pd.DataFrame:
    """Read all IQC lots from SQLite."""
    with sqlite3.connect(db_path) as conn:
        return pd.read_sql_query("SELECT * FROM iqc_lots", conn)


def calculate_supplier_scorecard_sql(db_path: Path = DB_PATH) -> pd.DataFrame:
    """Compute supplier KPIs directly in SQLite."""
    query = """
    SELECT
        supplier_id,
        supplier_name,
        commodity,
        region,
        COUNT(*) AS total_lots,
        SUM(lot_qty) AS total_lot_qty,
        SUM(inspected_qty) AS total_inspected_qty,
        SUM(defective_qty) AS total_defective_qty,
        ROUND(
            CASE
                WHEN SUM(inspected_qty) > 0
                THEN (CAST(SUM(defective_qty) AS REAL) / SUM(inspected_qty)) * 1000000.0
                ELSE 0.0
            END,
            2
        ) AS ppm,
        ROUND(
            AVG(CASE WHEN actual_delivery_date <= promised_date THEN 100.0 ELSE 0.0 END),
            2
        ) AS otd_pct,
        ROUND(
            AVG(CASE WHEN lot_status = 'Accepted' THEN 100.0 ELSE 0.0 END),
            2
        ) AS lar_pct,
        SUM(CASE WHEN lot_status = 'Rejected' THEN 1 ELSE 0 END) AS rejected_lots,
        SUM(CASE WHEN scar_status = 'Open' THEN 1 ELSE 0 END) AS open_scars
    FROM iqc_lots
    GROUP BY supplier_id, supplier_name, commodity, region
    ORDER BY ppm ASC;
    """
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query(query, conn)

    df["composite_score"] = [
        _compute_composite_score(row.ppm, row.otd_pct, row.lar_pct)
        for row in df.itertuples(index=False)
    ]
    df["grade"] = df["composite_score"].map(_score_to_grade)
    return df.sort_values("composite_score", ascending=False).reset_index(drop=True)


def calculate_supplier_scorecard_pandas(df: pd.DataFrame) -> pd.DataFrame:
    """Compute supplier KPIs in pandas for cross-verification against SQL."""
    if df.empty:
        return pd.DataFrame(
            columns=[
                "supplier_id",
                "supplier_name",
                "commodity",
                "region",
                "total_lots",
                "total_lot_qty",
                "total_inspected_qty",
                "total_defective_qty",
                "ppm",
                "otd_pct",
                "lar_pct",
                "rejected_lots",
                "open_scars",
                "composite_score",
                "grade",
            ]
        )

    work = df.copy()
    work["is_on_time"] = (work["actual_delivery_date"] <= work["promised_date"]).astype(float) * 100.0
    work["is_accepted"] = (work["lot_status"] == "Accepted").astype(float) * 100.0
    work["is_rejected"] = (work["lot_status"] == "Rejected").astype(int)
    work["is_open_scar"] = (work["scar_status"] == "Open").astype(int)

    grouped = (
        work.groupby(["supplier_id", "supplier_name", "commodity", "region"], as_index=False)
        .agg(
            total_lots=("lot_id", "count"),
            total_lot_qty=("lot_qty", "sum"),
            total_inspected_qty=("inspected_qty", "sum"),
            total_defective_qty=("defective_qty", "sum"),
            otd_pct=("is_on_time", "mean"),
            lar_pct=("is_accepted", "mean"),
            rejected_lots=("is_rejected", "sum"),
            open_scars=("is_open_scar", "sum"),
        )
    )

    grouped["ppm"] = (
        (grouped["total_defective_qty"] / grouped["total_inspected_qty"].replace(0, pd.NA))
        * 1_000_000.0
    ).fillna(0.0).round(2)
    grouped["otd_pct"] = grouped["otd_pct"].round(2)
    grouped["lar_pct"] = grouped["lar_pct"].round(2)

    grouped["composite_score"] = [
        _compute_composite_score(row.ppm, row.otd_pct, row.lar_pct)
        for row in grouped.itertuples(index=False)
    ]
    grouped["grade"] = grouped["composite_score"].map(_score_to_grade)
    return grouped.sort_values("composite_score", ascending=False).reset_index(drop=True)


def calculate_defect_pareto(df: pd.DataFrame) -> pd.DataFrame:
    """Build Pareto table of defective units by defect_type."""
    defects = df[df["defect_type"] != "None"]
    if defects.empty:
        return pd.DataFrame(columns=["defect_type", "defective_qty", "lot_count", "pct_share", "cum_pct"])

    pareto = (
        defects.groupby("defect_type", as_index=False)
        .agg(defective_qty=("defective_qty", "sum"), lot_count=("lot_id", "count"))
        .sort_values("defective_qty", ascending=False)
        .reset_index(drop=True)
    )
    total_defects = pareto["defective_qty"].sum()
    pareto["pct_share"] = ((pareto["defective_qty"] / total_defects) * 100.0).round(2)
    pareto["cum_pct"] = pareto["pct_share"].cumsum().round(2)
    return pareto


def calculate_monthly_trends(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate monthly PPM and OTD % trends."""
    if df.empty:
        return pd.DataFrame(columns=["month", "ppm", "otd_pct", "total_lots"])

    work = df.copy()
    work["month"] = pd.to_datetime(work["receipt_date"]).dt.to_period("M").astype(str)
    work["is_on_time"] = (work["actual_delivery_date"] <= work["promised_date"]).astype(float) * 100.0

    monthly = (
        work.groupby("month", as_index=False)
        .agg(
            total_lots=("lot_id", "count"),
            total_inspected=("inspected_qty", "sum"),
            total_defective=("defective_qty", "sum"),
            otd_pct=("is_on_time", "mean"),
        )
        .sort_values("month")
        .reset_index(drop=True)
    )
    monthly["ppm"] = ((monthly["total_defective"] / monthly["total_inspected"]) * 1_000_000.0).round(2)
    monthly["otd_pct"] = monthly["otd_pct"].round(2)
    return monthly[["month", "ppm", "otd_pct", "total_lots"]]


if __name__ == "__main__":
    db = build_database()
    scorecard = calculate_supplier_scorecard_sql(db)
    print(scorecard[["supplier_id", "supplier_name", "ppm", "otd_pct", "lar_pct", "composite_score", "grade"]])
