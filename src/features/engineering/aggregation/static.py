"""Refresh lifetime aggregates for the planned source range."""

from datetime import date

from sqlalchemy.engine import Engine

from features.engineering.aggregation.template_engine import render_template
from features.engineering.database_utils import build_bccp_src, create_bccp_indexes


def run_static_aggregate(engine: Engine, start_date: str, end_date: str) -> None:
    """Replace the lifetime snapshot only after all partitions have been validated."""
    date.fromisoformat(start_date)
    date.fromisoformat(end_date)
    source = build_bccp_src(engine, start_date, end_date)
    create_bccp_indexes(engine, analyze_sources=True, use_concurrently=True)
    sql = render_template(
        "lifetime_aggregate", BCCP_SRC=source, START_DATE=start_date, END_DATE=end_date
    )
    with engine.begin() as conn:
        conn.exec_driver_sql("TRUNCATE TABLE data_static.cus_lifetime")
        conn.exec_driver_sql(sql)
        if not conn.exec_driver_sql(
            "SELECT EXISTS(SELECT 1 FROM data_static.cus_lifetime)"
        ).scalar_one():
            raise ValueError("Empty static feature table")
