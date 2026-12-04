"""Interactive Supplier Quality Scorecard Dashboard (Streamlit + Plotly + Motion Graphics)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import streamlit.components.v1 as components

from src.scorecard_pipeline import (
    DB_PATH,
    build_database,
    calculate_defect_pareto,
    calculate_monthly_trends,
    calculate_supplier_scorecard_pandas,
    load_lots_from_db,
)

st.set_page_config(
    page_title="Supplier Quality Scorecard | IQC Telemetry",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

GRADE_COLORS = {
    "A": "#10B981",
    "B": "#F59E0B",
    "C": "#EF4444",
}

PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(15,23,42,0.45)",
    font=dict(family="Inter, system-ui, sans-serif", color="#E2E8F0", size=12),
    hoverlabel=dict(bgcolor="#0F172A", bordercolor="#334155", font_color="#F8FAFC"),
    xaxis=dict(gridcolor="rgba(148,163,184,0.12)", zerolinecolor="rgba(148,163,184,0.2)"),
    yaxis=dict(gridcolor="rgba(148,163,184,0.12)", zerolinecolor="rgba(148,163,184,0.2)"),
)


def inject_custom_css() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@500;700&family=Space+Grotesk:wght@600;700&display=swap');

        :root {
            --bg-main: #090D16;
            --bg-card: #111827;
            --border-subtle: rgba(148, 163, 184, 0.16);
            --text-primary: #F8FAFC;
            --text-muted: #94A3B8;
            --accent-cyan: #38BDF8;
        }

        .stApp {
            background: radial-gradient(circle at 15% 10%, rgba(56, 189, 248, 0.08), transparent 35%),
                        radial-gradient(circle at 85% 0%, rgba(16, 185, 129, 0.07), transparent 30%),
                        var(--bg-main);
            font-family: 'Inter', system-ui, sans-serif;
            color: var(--text-primary);
        }

        h1, h2, h3 {
            font-family: 'Space Grotesk', system-ui, sans-serif !important;
            letter-spacing: -0.02em;
        }

        /* Hero Header */
        .hero-banner {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
            padding: 1.25rem 1.5rem;
            background: linear-gradient(135deg, rgba(17, 24, 39, 0.92), rgba(15, 23, 42, 0.78));
            border: 1px solid var(--border-subtle);
            border-radius: 14px;
            margin-bottom: 1.25rem;
        }

        .hero-title {
            font-family: 'Space Grotesk', sans-serif;
            font-size: 1.85rem;
            font-weight: 700;
            margin: 0;
            color: #F8FAFC;
        }

        .hero-sub {
            color: var(--text-muted);
            font-size: 0.9rem;
            margin-top: 0.25rem;
        }

        .telemetry-badge {
            display: inline-flex;
            align-items: center;
            gap: 0.5rem;
            padding: 0.4rem 0.85rem;
            border-radius: 999px;
            background: rgba(16, 185, 129, 0.12);
            border: 1px solid rgba(16, 185, 129, 0.35);
            color: #34D399;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.75rem;
            font-weight: 600;
            letter-spacing: 0.05em;
        }

        .pulse-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #10B981;
        }

        @media (prefers-reduced-motion: no-preference) {
            .hero-banner {
                animation: slideFadeIn 0.45s cubic-bezier(0.16, 1, 0.3, 1) both;
            }
            .pulse-dot {
                animation: pulseRing 2.2s ease-in-out infinite;
            }
        }

        @keyframes slideFadeIn {
            from { opacity: 0; transform: translateY(10px); }
            to { opacity: 1; transform: translateY(0); }
        }

        @keyframes pulseRing {
            0%, 100% { transform: scale(1); opacity: 1; }
            50% { transform: scale(1.45); opacity: 0.45; }
        }

        /* Section Containers */
        .chart-card {
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 14px;
            padding: 1rem 1.15rem 0.5rem 1.15rem;
            margin-bottom: 1rem;
        }

        section[data-testid="stSidebar"] {
            background-color: #0D1320;
            border-right: 1px solid var(--border-subtle);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_animated_kpi_strip(
    ppm: float,
    otd: float,
    lar: float,
    lots_count: int,
    open_scars: int,
) -> None:
    """Render compositor-friendly animated KPI cards with count-up motion."""
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Inter:wght@500;600&family=JetBrains+Mono:wght@600;700&display=swap');
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      body {{ background: transparent; font-family: 'Inter', system-ui, sans-serif; color: #F8FAFC; overflow: hidden; }}
      .grid {{
        display: grid;
        grid-template-columns: repeat(5, minmax(0, 1fr));
        gap: 12px;
        padding: 4px 2px;
      }}
      @media (max-width: 900px) {{
        .grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      }}
      .card {{
        position: relative;
        background: linear-gradient(180deg, rgba(17, 24, 39, 0.95), rgba(15, 23, 42, 0.85));
        border: 1px solid rgba(148, 163, 184, 0.18);
        border-radius: 12px;
        padding: 14px 16px;
        transition: transform 0.2s ease, border-color 0.2s ease;
      }}
      .card:hover {{
        transform: translateY(-2px);
        border-color: rgba(56, 189, 248, 0.45);
      }}
      .card::before {{
        content: "";
        position: absolute;
        top: 0; left: 16px; right: 16px; height: 2px;
        border-radius: 2px;
        background: var(--accent, #38BDF8);
        opacity: 0.85;
      }}
      .label {{
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #94A3B8;
        margin-bottom: 8px;
      }}
      .value {{
        font-family: 'JetBrains Mono', monospace;
        font-size: 1.65rem;
        font-weight: 700;
        font-variant-numeric: tabular-nums;
        color: #F8FAFC;
      }}
      .sub {{
        font-size: 0.72rem;
        color: #64748B;
        margin-top: 4px;
      }}
      @media (prefers-reduced-motion: no-preference) {{
        .card {{
          opacity: 0;
          transform: translateY(12px);
          animation: cardIn 0.45s cubic-bezier(0.16, 1, 0.3, 1) forwards;
        }}
        .card:nth-child(1) {{ animation-delay: 0.04s; }}
        .card:nth-child(2) {{ animation-delay: 0.10s; }}
        .card:nth-child(3) {{ animation-delay: 0.16s; }}
        .card:nth-child(4) {{ animation-delay: 0.22s; }}
        .card:nth-child(5) {{ animation-delay: 0.28s; }}
      }}
      @keyframes cardIn {{
        to {{ opacity: 1; transform: translateY(0); }}
      }}
    </style>
    </head>
    <body>
      <div class="grid">
        <div class="card" style="--accent: #38BDF8;">
          <div class="label">Overall PPM</div>
          <div class="value" data-target="{ppm}" data-decimals="1" data-suffix="">{ppm:,.1f}</div>
          <div class="sub">Target &le; 2,500 PPM</div>
        </div>
        <div class="card" style="--accent: #10B981;">
          <div class="label">On-Time Delivery</div>
          <div class="value" data-target="{otd}" data-decimals="1" data-suffix="%">{otd:.1f}%</div>
          <div class="sub">Target &ge; 92.0%</div>
        </div>
        <div class="card" style="--accent: #A855F7;">
          <div class="label">Lot Acceptance (LAR)</div>
          <div class="value" data-target="{lar}" data-decimals="1" data-suffix="%">{lar:.1f}%</div>
          <div class="sub">Zero-defect lots</div>
        </div>
        <div class="card" style="--accent: #6366F1;">
          <div class="label">Lots Inspected</div>
          <div class="value" data-target="{lots_count}" data-decimals="0" data-suffix="">{lots_count:,}</div>
          <div class="sub">IQC receiving volume</div>
        </div>
        <div class="card" style="--accent: #EF4444;">
          <div class="label">Open SCARs</div>
          <div class="value" data-target="{open_scars}" data-decimals="0" data-suffix="">{open_scars}</div>
          <div class="sub">Pending corrective action</div>
        </div>
      </div>
      <script>
        const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        if (!reduced) {{
          document.querySelectorAll('.value').forEach((el) => {{
            const target = parseFloat(el.dataset.target);
            const decimals = parseInt(el.dataset.decimals, 10);
            const suffix = el.dataset.suffix || '';
            const duration = 650;
            const start = performance.now();
            function tick(now) {{
              const progress = Math.min((now - start) / duration, 1);
              const eased = 1 - Math.pow(1 - progress, 3);
              const current = target * eased;
              el.textContent = current.toLocaleString('en-US', {{
                minimumFractionDigits: decimals,
                maximumFractionDigits: decimals,
              }}) + suffix;
              if (progress < 1) requestAnimationFrame(tick);
            }}
            requestAnimationFrame(tick);
          }});
        }}
      </script>
    </body>
    </html>
    """
    components.html(html, height=122)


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
        <div class="hero-banner">
            <div>
                <h1 class="hero-title">Supplier Quality Scorecard</h1>
                <div class="hero-sub">Incoming Quality Control (IQC) · PPM · On-Time Delivery (OTD) · SCAR Tracking</div>
            </div>
            <div class="telemetry-badge">
                <span class="pulse-dot"></span>
                <span>SQLITE + PANDAS VERIFIED</span>
            </div>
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

    render_animated_kpi_strip(overall_ppm, overall_otd, overall_lar, len(filtered_df), open_scars)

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
        fig_quad.add_hline(y=2500, line_dash="dash", line_color="#64748B", annotation_text="Target <= 2,500 PPM")
        fig_quad.add_vline(x=92, line_dash="dash", line_color="#64748B", annotation_text="Target >= 92% OTD")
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
                    marker_color="#38BDF8",
                ),
                secondary_y=False,
            )
            fig_pareto.add_trace(
                go.Scatter(
                    x=pareto_df["defect_type"],
                    y=pareto_df["cum_pct"],
                    name="Cumulative %",
                    mode="lines+markers",
                    marker_color="#EF4444",
                    line=dict(width=2.5),
                ),
                secondary_y=True,
            )
            fig_pareto.update_yaxes(title_text="Defective Units", secondary_y=False, gridcolor="rgba(148,163,184,0.12)")
            fig_pareto.update_yaxes(title_text="Cumulative %", range=[0, 105], secondary_y=True, showgrid=False)
            fig_pareto.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(15,23,42,0.45)",
                font=dict(family="Inter, system-ui, sans-serif", color="#E2E8F0", size=12),
                height=380,
                margin=dict(l=10, r=10, t=20, b=20),
            )
            st.plotly_chart(fig_pareto, use_container_width=True)

    with col_t:
        st.subheader("Monthly PPM & OTD % Trend")
        fig_trend = make_subplots(specs=[[{"secondary_y": True}]])
        fig_trend.add_trace(
            go.Bar(x=trends_df["month"], y=trends_df["ppm"], name="PPM", marker_color="#6366F1", opacity=0.75),
            secondary_y=False,
        )
        fig_trend.add_trace(
            go.Scatter(
                x=trends_df["month"],
                y=trends_df["otd_pct"],
                name="OTD %",
                mode="lines+markers",
                marker_color="#10B981",
                line=dict(width=2.5),
            ),
            secondary_y=True,
        )
        fig_trend.update_yaxes(title_text="PPM", secondary_y=False, gridcolor="rgba(148,163,184,0.12)")
        fig_trend.update_yaxes(title_text="OTD %", range=[0, 105], secondary_y=True, showgrid=False)
        fig_trend.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(15,23,42,0.45)",
            font=dict(family="Inter, system-ui, sans-serif", color="#E2E8F0", size=12),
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
