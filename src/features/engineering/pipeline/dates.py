"""Date-range and window-size helpers for feature generation."""

from __future__ import annotations

import datetime as dt
import re

import pandas as pd
from sqlalchemy import text

from features.engineering.config.app_config import get_config
from features.engineering.logging_config import get_logger

logger = get_logger("pipeline_dates")


def _yymm_to_date(yymm: str) -> dt.date:
    year = int(yymm[:2])
    month = int(yymm[2:])
    return dt.date(2000 + year, month, 1)


def resolve_month_plan(engine, start_value=None, end_value=None):
    """Calculate month range and window sizes for feature generation.

    Args:
        engine: Database engine
        start_value: Override start date (YYYY-MM-DD), default from config STATIC_DATA_START
        end_value: Last month, inferred from BCCP partitions when omitted.

    Returns:
        (start_date, end_date, months_range, window_sizes)
    """
    cfg = get_config()

    # Determine start date
    if start_value:
        start_date = pd.Timestamp(start_value)
    else:
        start_date = pd.Timestamp(cfg.features.static_data_start_date)

    # Determine end date
    if end_value:
        end_date = pd.to_datetime(end_value)
    else:
        end_date = _auto_end_date_from_db(engine)

    # Normalize to first day of month
    start_date = pd.Timestamp(start_date.year, start_date.month, 1)
    end_date = pd.Timestamp(end_date.year, end_date.month, 1)

    # Generate all months in range
    months = pd.date_range(start_date, end_date, freq="MS")
    if len(months) == 0:
        raise SystemExit("No months in given range")

    # Calculate window sizes using config
    available_months = len(months)
    min_window = cfg.features.window_sizes_min
    max_window_cfg = cfg.features.window_sizes_max

    # Rule: max window size = number of months - 2.
    auto_max_window = max(1, available_months - 2)
    if max_window_cfg is None:
        max_window = auto_max_window
    else:
        max_window = min(max_window_cfg, auto_max_window)

    if min_window > max_window:
        raise ValueError("Not enough monthly inputs for configured feature windows")
    window_sizes = list(range(min_window, max_window + 1))
    logger.info(
        f"Date plan: {len(months)} months available ({start_date.date()} to {end_date.date()})"
    )
    logger.info(
        f"Window config: min={cfg.features.window_sizes_min}, max={cfg.features.window_sizes_max}"
    )
    logger.info(
        f"Calculated window sizes: {len(window_sizes)} sizes ({min_window} to {max_window})"
    )

    return start_date, end_date, months, window_sizes


def _auto_end_date_from_db(db_engine) -> dt.date:
    """Auto-detect end date from bccp_orderitem_YYMM tables.

    Only uses bccp tables as source of truth - directly queries public schema
    for all tables matching bccp_orderitem_* pattern.
    """
    # Query information_schema directly for bccp tables
    bccp_sql = """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public' AND table_name LIKE 'bccp_orderitem_%'
        ORDER BY table_name DESC
    """

    with db_engine.connect() as conn:
        result = conn.execute(text(bccp_sql))
        rows = result.fetchall()
        yymm_list = []

        # Extract YYMM from table names
        for row in rows:
            table_name = row[0]
            matched = re.match(r"bccp_orderitem_(\d{4})$", table_name)
            if matched:
                yymm_list.append(matched.group(1))

        if yymm_list:
            max_yymm = max(yymm_list)
            bccp_max = _yymm_to_date(max_yymm)
            logger.info(
                f"[BCCP] Found {len(yymm_list)} BCCP tables, latest: {max_yymm} = {bccp_max}"
            )
            return bccp_max
        else:
            logger.warning(f"[BCCP] Query returned {len(rows)} table rows but no regex matches")

    raise ValueError("No bccp_orderitem_YYMM tables")
