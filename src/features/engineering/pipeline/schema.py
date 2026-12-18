"""Prepare the feature schemas without clearing existing snapshots."""

from pathlib import Path

from sqlalchemy.engine import Engine


def ensure_pipeline_schemas(engine: Engine, static_sql_path: Path) -> None:
    """Create the schemas and lifetime table once."""
    ddl = static_sql_path.read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.exec_driver_sql("CREATE SCHEMA IF NOT EXISTS data_static")
        conn.exec_driver_sql("CREATE SCHEMA IF NOT EXISTS data_window")
        conn.exec_driver_sql(ddl)
