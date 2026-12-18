"""Render SQL for window feature tables."""

import pandas as pd  # pyright: ignore[reportMissingImports]

from features.engineering.aggregation.template_engine import render_template


def build_relative_suffix(month_offset: int) -> str:
    if month_offset == 0:
        return "last"
    return f"{month_offset}m_ago"


def render_window_sqls(
    table_name: str,
    start_date: str,
    end_date: str,
    start_ym: str,
    end_ym: str,
    window_size: int,
    window_source_table: str,
    complaint_source_table: str,
    bccp_source_table: str,
) -> tuple[str, str]:
    start = pd.to_datetime(start_date)
    end = pd.to_datetime(end_date)
    months = pd.date_range(start, end, freq="MS")
    month_keys = [m.strftime("%y%m") for m in months]
    rel_suffixes = [
        build_relative_suffix(len(month_keys) - 1 - idx) for idx in range(len(month_keys))
    ]

    case_parts = []
    cols_parts = []
    select_parts = []
    insert_parts = []

    monthly_metrics = [
        ("item", "item_sum", "BIGINT"),
        ("revenue", "revenue_sum", "BIGINT"),
        ("complaint", "complaint_sum", "BIGINT"),
        ("delay", "delay_sum", "BIGINT"),
        ("nodone", "nodone_sum", "BIGINT"),
        ("order_score", "order_score_avg", "DOUBLE PRECISION"),
        ("satisfaction", "satisfaction_avg", "DOUBLE PRECISION"),
    ]
    for month_key, rel_suffix in zip(month_keys, rel_suffixes, strict=True):
        for prefix, source, dtype in monthly_metrics:
            column = f'"{prefix}_{rel_suffix}"'
            case_parts.append(
                f"MAX(CASE WHEN month_key = '{month_key}' THEN {source} END) AS {column}"
            )
            cols_parts.append(f"    {column} {dtype}")
            select_parts.append(f"mp.{column} AS {column}")
            insert_parts.append(column)

    table_safe = table_name.replace(".", "_")
    create_sql = render_template(
        "sliding_table",
        TABLE_NAME=table_name,
        TABLE_SAFE=table_safe,
        MONTHLY_COLUMNS=",\n".join(cols_parts),
    )

    insert_sql = render_template(
        "sliding_aggregate",
        TABLE_NAME=table_name,
        START_DATE=start_date,
        END_DATE=end_date,
        WINDOW_SIZE=window_size,
        START_YM=start_ym,
        END_YM=end_ym,
        WINDOW_SOURCE_TABLE=window_source_table,
        COMPLAINT_SOURCE_TABLE=complaint_source_table,
        BCCP_SOURCE_TABLE=bccp_source_table,
        MONTHLY_CASE_STATEMENTS=",\n        ".join(case_parts),
        MONTHLY_SELECT_COLUMNS=", ".join(select_parts),
        MONTHLY_COLUMNS_LIST=", ".join(insert_parts),
    )

    return create_sql, insert_sql
