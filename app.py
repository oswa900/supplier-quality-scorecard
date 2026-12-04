"""Supplier Quality Scorecard Dashboard (Streamlit + Plotly)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from src.scorecard_pipeline import (
    DB_PATH,
    build_database,
    calculate_defect_pareto,
    calculate_monthly_trends,
    calculate_supplier_scorecard_pandas,
    load_lots_from_db,
)

st.set_page_config(
    page_title="Supplier Quality Scorecard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

GRADE_COLORS = {
    "A": "#059669",
    "B": "#D97706",
    "C": "#DC2626",
}

PLOTLY_LAYOUT = dict(
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    font=dict(family="IBM Plex Sans, system-ui, sans-serif", color="#0F172A", size=12),
    hoverlabel=dict(bgcolor="#0F172A", bordercolor="#0F172A", font_color="#FFFFFF"),
    xaxis=dict(gridcolor="#F1F5F9", linecolor="#CBD5E1", zerolinecolor="#CBD5E1"),
    yaxis=dict(gridcolor="#F1F5F9", linecolor="#CBD5E1", zerolinecolor="#CBD5E1"),
)


def inject_custom_css() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500;600&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');

        .stApp {
            background-color: #F8FAFC;
            font-family: 'IBM Plex Sans', system-ui, sans-serif;
            color: #0F172A;
        }

        h1, h2, h3 {
            font-family: 'IBM Plex Sans', system-ui, sans-serif !important;
            color: #0F172A !important;
            letter-spacing: -0.02em;
        }

        section[data-testid="stSidebar"] {
            background-color: #FFFFFF;
            border-right: 1px solid #E2E8F0;
        }

        .page-header {
            border-bottom: 1px solid #E2E8F0;
            padding-bottom: 0.9rem;
            margin-bottom: 1.25rem;
        }

        .page-title {
            font-size: 1.75rem;
            font-weight: 700;
            color: #0F172A;
            margin: 0;
        }

        .page-meta {
            font-family: 'IBM Plex Mono', monospace;
            font-size: 0.8rem;
            color: #64748B;
            margin-top: 0.25rem;
        }

        div[data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 6px;
            padding: 0.85rem 1rem;
        }

        div[data-testid="stMetricLabel"] {
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: #64748B;
        }

        div[data-testid="stMetricValue"] {
            font-family: 'IBM Plex Mono', monospace;
            font-size: 1.6rem;
            font-weight: 600;
            color: #0F172A;
        }

        @media (prefers-reduced-motion: no-preference) {
            .main .block-container {
                animation: fadeIn 0.22s ease-out both;
            }
        }

        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(4px); }
            to { opacity: 1; transform: translateY(0); }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data
def get_lots_data() -> pd.DataFrame:
    if not DB_PATH.exists():
        build_database()
    df = load_lots_from_db(DB_PATH)
    df["receipt_date"] = pd.to_datetime(df["receipt_date"])
    return df


def main() -> None:
    inject_custom_css()

    st.markdown(
        """
        <div class="page-header">
            <h1 class="page-title">Supplier Quality Scorecard</h1>
            <div class="page-meta">IQC Receiving Inspection · PPM · On-Time Delivery (OTD) · SCAR Tracking</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    lots_df = get_lots_data()

    # Sidebar filters
    st.sidebar.header("Filters")
    min_date = lots_df["receipt_date"].min().date()
    max_date = lots_df["receipt_date"].max().date()
    date_range = st.sidebar.date_input(
        "Receipt Date Range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )

    commodities = sorted(lots_df["commodity"].unique().tolist())
    selected_commodities = st.sidebar.multiselect(
        "Commodity", options=commodities, default=commodities
    )

    regions = sorted(lots_df["region"].unique().tolist())
    selected_regions = st.sidebar.multiselect(
        "Region", options=regions, default=regions
    )

    if isinstance(date_range, tuple) and len(date_range) == 2:
        start_d, end_d = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
    else:
        start_d, end_d = pd.Timestamp(min_date), pd.Timestamp(max_date)

    filtered_df = lots_df[
        (lots_df["receipt_date"] >= start_d)
        & (lots_df["receipt_date"] <= end_d)
        & (lots_df["commodity"].isin(selected_commodities))
        & (lots_df["region"].isin(selected_regions))
    ].copy()

    if filtered_df.empty:
        st.warning("No IQC lot records match the selected filters.")
        return

    scorecard_df = calculate_supplier_scorecard_pandas(filtered_df)
    pareto_df = calculate_defect_pareto(filtered_df)
    trends_df = calculate_monthly_trends(filtered_df)

    # Top-level KPIs
    total_inspected = int(filtered_df["inspected_qty"].sum())
    total_defective = int(filtered_df["defective_qty"].sum())
    overall_ppm = round((total_defective / total_inspected) * 1_000_000.0, 1) if total_inspected else 0.0
    overall_otd = round(
        (filtered_df["actual_delivery_date"] <= filtered_df["promised_date"]).mean() * 100.0, 1
    )
    overall_lar = round((filtered_df["lot_status"] == "Accepted").mean() * 100.0, 1)
    open_scars = int((filtered_df["scar_status"] == "Open").sum())

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Overall PPM", f"{overall_ppm:,.1f}")
    k2.metric("On-Time Delivery", f"{overall_otd:.1f}%")
    k3.metric("Lot Acceptance (LAR)", f"{overall_lar:.1f}%")
    k4.metric("Lots Inspected", f"{len(filtered_df):,}")
    k5.metric("Open SCARs", f"{open_scars}")

    st.write("")

    # Row 1: Supplier Ranking + PPM vs OTD Quadrant
    col_left, col_right = st.columns([1.2, 1])

    with col_left:
        st.subheader("Supplier Composite Score & Grade")
        fig_rank = px.bar(
            scorecard_df.sort_values("composite_score", ascending=True),
            x="composite_score",
            y="supplier_name",
            color="grade",
            color_discrete_map=GRADE_COLORS,
            orientation="h",
            text="composite_score",
            hover_data=["commodity", "ppm", "otd_pct", "lar_pct", "open_scars"],
            labels={"composite_score": "Composite Score (0-100)", "supplier_name": "", "grade": "Grade"},
        )
        fig_rank.update_traces(texttemplate="%{text:.1f}", textposition="outside", marker_line_width=0)
        fig_rank.update_layout(**PLOTLY_LAYOUT, xaxis_range=[0, 108], height=420, margin=dict(l=10, r=20, t=20, b=20))
        st.plotly_chart(fig_rank, use_container_width=True)

    with col_right:
        st.subheader("Quality (PPM) vs. Delivery (OTD %)")
        fig_quad = px.scatter(
            scorecard_df,
            x="otd_pct",
            y="ppm",
            size="total_lot_qty",
            color="grade",
            color_discrete_map=GRADE_COLORS,
            hover_name="supplier_name",
            hover_data=["commodity", "lar_pct", "composite_score"],
            labels={"otd_pct": "On-Time Delivery (%)", "ppm": "Defect Rate (PPM)"},
        )
        fig_quad.add_hline(y=2500, line_dash="dash", line_color="#94A3B8", annotation_text="Target <= 2,500 PPM")
        fig_quad.add_vline(x=92, line_dash="dash", line_color="#94A3B8", annotation_text="Target >= 92% OTD")
        fig_quad.update_layout(**PLOTLY_LAYOUT, height=420, margin=dict(l=10, r=20, t=20, b=20))
        st.plotly_chart(fig_quad, use_container_width=True)

    # Row 2: Defect Pareto + Monthly Trends
    col_p, col_t = st.columns(2)

    with col_p:
        st.subheader("Defect Pareto Analysis")
        if pareto_df.empty:
            st.info("No defects recorded in the selected period.")
        else:
            fig_pareto = make_subplots(specs=[[{"secondary_y": True}]])
            fig_pareto.add_trace(
                go.Bar(
                    x=pareto_df["defect_type"],
                    y=pareto_df["defective_qty"],
                    name="Defective Units",
                    marker_color="#1E293B",
                ),
                secondary_y=False,
            )
            fig_pareto.add_trace(
                go.Scatter(
                    x=pareto_df["defect_type"],
                    y=pareto_df["cum_pct"],
                    name="Cumulative %",
                    mode="lines+markers",
                    marker_color="#DC2626",
                    line=dict(width=2),
                ),
                secondary_y=True,
            )
            fig_pareto.update_yaxes(title_text="Defective Units", secondary_y=False, gridcolor="#F1F5F9")
            fig_pareto.update_yaxes(title_text="Cumulative %", range=[0, 105], secondary_y=True, showgrid=False)
            fig_pareto.update_layout(
                paper_bgcolor="#FFFFFF",
                plot_bgcolor="#FFFFFF",
                font=dict(family="IBM Plex Sans, system-ui, sans-serif", color="#0F172A", size=12),
                height=380,
                margin=dict(l=10, r=10, t=20, b=20),
            )
            st.plotly_chart(fig_pareto, use_container_width=True)

    with col_t:
        st.subheader("Monthly PPM & OTD % Trend")
        fig_trend = make_subplots(specs=[[{"secondary_y": True}]])
        fig_trend.add_trace(
            go.Bar(x=trends_df["month"], y=trends_df["ppm"], name="PPM", marker_color="#475569", opacity=0.8),
            secondary_y=False,
        )
        fig_trend.add_trace(
            go.Scatter(
                x=trends_df["month"],
                y=trends_df["otd_pct"],
                name="OTD %",
                mode="lines+markers",
                marker_color="#059669",
                line=dict(width=2),
            ),
            secondary_y=True,
        )
        fig_trend.update_yaxes(title_text="PPM", secondary_y=False, gridcolor="#F1F5F9")
        fig_trend.update_yaxes(title_text="OTD %", range=[0, 105], secondary_y=True, showgrid=False)
        fig_trend.update_layout(
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#FFFFFF",
            font=dict(family="IBM Plex Sans, system-ui, sans-serif", color="#0F172A", size=12),
            height=380,
            margin=dict(l=10, r=10, t=20, b=20),
        )
        st.plotly_chart(fig_trend, use_container_width=True)

    st.divider()

    # Scorecard Table + Export
    st.subheader("Supplier Scorecard Summary")
    st.dataframe(
        scorecard_df[
            [
                "supplier_id",
                "supplier_name",
                "commodity",
                "region",
                "total_lots",
                "ppm",
                "otd_pct",
                "lar_pct",
                "rejected_lots",
                "open_scars",
                "composite_score",
                "grade",
            ]
        ],
        use_container_width=True,
        hide_index=True,
    )

    csv_bytes = scorecard_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download Scorecard CSV",
        data=csv_bytes,
        file_name="supplier_quality_scorecard.csv",
        mime="text/csv",
    )


if __name__ == "__main__":
    main()
