"""Unit tests verifying SQL and pandas KPI parity and scorecard logic."""

from __future__ import annotations

import pandas as pd
import pytest

from src.generate_data import generate_iqc_dataset, save_dataset
from src.scorecard_pipeline import (
    build_database,
    calculate_defect_pareto,
    calculate_monthly_trends,
    calculate_supplier_scorecard_pandas,
    calculate_supplier_scorecard_sql,
)


@pytest.fixture()
def sample_env(tmp_path):
    csv_path = tmp_path / "iqc.csv"
    db_path = tmp_path / "iqc.db"
    df = generate_iqc_dataset(n_lots=200, seed=123)
    save_dataset(df, csv_path)
    build_database(csv_path, db_path)
    return df, db_path


def test_sql_and_pandas_kpis_match(sample_env):
    df, db_path = sample_env
    sql_df = calculate_supplier_scorecard_sql(db_path).sort_values("supplier_id").reset_index(drop=True)
    pd_df = calculate_supplier_scorecard_pandas(df).sort_values("supplier_id").reset_index(drop=True)

    pd.testing.assert_frame_equal(sql_df, pd_df, check_dtype=False, rtol=1e-2)


def test_pareto_cumulative_reaches_100(sample_env):
    df, _ = sample_env
    pareto = calculate_defect_pareto(df)
    assert not pareto.empty
    assert pareto["cum_pct"].iloc[-1] == pytest.approx(100.0, abs=0.2)


def test_monthly_trends_non_empty(sample_env):
    df, _ = sample_env
    trends = calculate_monthly_trends(df)
    assert not trends.empty
    assert (trends["ppm"] >= 0).all()
    assert ((trends["otd_pct"] >= 0) & (trends["otd_pct"] <= 100)).all()
