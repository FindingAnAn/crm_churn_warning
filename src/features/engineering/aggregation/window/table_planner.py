"""Planning helpers for existing and recomputation window tables."""

import re
from collections.abc import Sequence

from sqlalchemy import inspect
from sqlalchemy.engine import Engine


def split_tables_to_keep_and_recompute(
    existing_tables: Sequence[str], recompute_last_n: int
) -> tuple[list[str], list[str]]:
    if recompute_last_n <= 0:
        return existing_tables, []
    if len(existing_tables) <= recompute_last_n:
        return [], existing_tables
    return existing_tables[:-recompute_last_n], existing_tables[-recompute_last_n:]


def list_empty_tables(
    engine: Engine, schema_name: str, table_names: Sequence[str], logger
) -> list[str]:
    if not table_names:
        return []

    empty_tables = []
    with engine.begin() as conn:
        for table_name in table_names:
            if schema_name != "data_window" or not re.fullmatch(
                r"cus_feature_[0-9]+m_[0-9]{4}_[0-9]{4}", table_name
            ):
                raise ValueError("Invalid feature table")
            qualified_name = f"{schema_name}.{table_name}"
            result = conn.exec_driver_sql(
                f"SELECT EXISTS (SELECT 1 FROM {qualified_name} LIMIT 1);"  # noqa: S608
            )
            has_rows = bool(result.scalar())
            if not has_rows:
                empty_tables.append(table_name)

    return empty_tables


def list_existing_window_tables(engine: Engine) -> list[str]:
    inspector = inspect(engine)
    table_names = inspector.get_table_names(schema="data_window")
    return sorted([name for name in table_names if name.startswith("cus_feature_")])


def parse_window_size(table_name: str) -> int:
    """Validate the snapshot naming contract."""
    match = re.fullmatch(r"cus_feature_([0-9]+)m_[0-9]{4}_[0-9]{4}", table_name)
    if not match:
        raise ValueError(f"Invalid window name: {table_name}")
    return int(match[1])
