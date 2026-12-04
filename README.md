# Supplier Quality Scorecard

Incoming Quality Control (IQC) and supplier performance analytics pipeline and interactive dashboard built with **Python, SQLite, pandas, Streamlit, and Plotly**.

Tracks **PPM (Parts Per Million)**, **On-Time Delivery (OTD %)**, **Lot Acceptance Rate (LAR %)**, **SCARs (Supplier Corrective Action Requests)**, and **Composite Supplier Grades (A / B / C)**. All KPIs are cross-verified between **SQL** and **pandas** in automated tests.

## Key Features

- **SQL & pandas Parity:** Supplier KPIs (PPM, OTD %, LAR %, Open SCARs, Composite Score) are computed in SQLite and verified against pandas in `pytest`.
- **Composite Grading (A / B / C):** Weighted scoring model (`50% PPM + 30% OTD + 20% LAR`) to classify suppliers and flag at-risk vendors.
- **Interactive Dashboard (`app.py`):**
  - Top-level plant IQC KPIs and sidebar filters (date range, commodity, region).
  - Supplier composite score ranking & PPM vs. OTD target quadrant.
  - Defect Pareto chart with cumulative percentage curve.
  - Monthly PPM & OTD % trend analysis and CSV export.

## Project Structure

```text
supplier-quality-scorecard/
├── .github/workflows/ci.yml    # GitHub Actions CI (pytest)
├── data/
│   ├── iqc_inspections.csv     # Generated IQC lot inspection records
│   └── supplier_quality.db     # SQLite database built by pipeline
├── src/
│   ├── generate_data.py        # Synthetic IQC & delivery data generator
│   └── scorecard_pipeline.py   # SQLite loader, SQL & pandas KPI engine
├── tests/
│   └── test_scorecard.py       # SQL vs. pandas parity & Pareto tests
├── app.py                      # Streamlit + Plotly dashboard
├── requirements.txt
└── README.md
```

## Quickstart

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Generate data and build SQLite database
python src/generate_data.py
python src/scorecard_pipeline.py

# 3. Run tests
pytest -v

# 4. Launch dashboard
streamlit run app.py
```
