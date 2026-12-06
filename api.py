"""FastAPI backend serving Supplier Quality Scorecard data from SQLite."""

from __future__ import annotations

import io
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from src.scorecard_pipeline import (
    DB_PATH,
    build_database,
    calculate_defect_pareto,
    calculate_monthly_trends,
    calculate_supplier_scorecard_pandas,
    load_lots_from_db,
)

FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"

app = FastAPI(title="Supplier Quality Scorecard API")


def _get_filtered_lots(
    start_date: str | None = None,
    end_date: str | None = None,
    commodity: str | None = None,
    region: str | None = None,
):
    if not DB_PATH.exists():
        build_database()
    df = load_lots_from_db(DB_PATH)
    if start_date:
        df = df[df["receipt_date"] >= start_date]
    if end_date:
        df = df[df["receipt_date"] <= end_date]
    if commodity and commodity != "All":
        df = df[df["commodity"] == commodity]
    if region and region != "All":
        df = df[df["region"] == region]
    return df


@app.get("/")
def serve_index():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/filters")
def get_filters():
    df = _get_filtered_lots()
    return {
        "min_date": str(df["receipt_date"].min()),
        "max_date": str(df["receipt_date"].max()),
        "commodities": sorted(df["commodity"].unique().tolist()),
        "regions": sorted(df["region"].unique().tolist()),
    }


@app.get("/api/scorecard")
def get_scorecard(
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    commodity: str | None = Query(default="All"),
    region: str | None = Query(default="All"),
):
    df = _get_filtered_lots(start_date, end_date, commodity, region)
    if df.empty:
        return {
            "kpis": {
                "ppm": 0.0,
                "otd_pct": 0.0,
                "lar_pct": 0.0,
                "total_lots": 0,
                "open_scars": 0,
            },
            "scorecard": [],
            "pareto": [],
            "trends": [],
        }

    total_inspected = int(df["inspected_qty"].sum())
    total_defective = int(df["defective_qty"].sum())
    overall_ppm = round((total_defective / total_inspected) * 1_000_000.0, 1) if total_inspected else 0.0
    overall_otd = round((df["actual_delivery_date"] <= df["promised_date"]).mean() * 100.0, 1)
    overall_lar = round((df["lot_status"] == "Accepted").mean() * 100.0, 1)
    open_scars = int((df["scar_status"] == "Open").sum())

    scorecard_df = calculate_supplier_scorecard_pandas(df)
    pareto_df = calculate_defect_pareto(df)
    trends_df = calculate_monthly_trends(df)

    return {
        "kpis": {
            "ppm": overall_ppm,
            "otd_pct": overall_otd,
            "lar_pct": overall_lar,
            "total_lots": int(len(df)),
            "open_scars": open_scars,
        },
        "scorecard": scorecard_df.to_dict(orient="records"),
        "pareto": pareto_df.to_dict(orient="records"),
        "trends": trends_df.to_dict(orient="records"),
    }


@app.get("/api/export")
def export_csv(
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    commodity: str | None = Query(default="All"),
    region: str | None = Query(default="All"),
):
    df = _get_filtered_lots(start_date, end_date, commodity, region)
    scorecard_df = calculate_supplier_scorecard_pandas(df)
    buf = io.StringIO()
    scorecard_df.to_csv(buf, index=False)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=supplier_quality_scorecard.csv"},
    )


app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
