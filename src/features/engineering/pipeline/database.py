"""Database connection and source validation helpers for feature generation."""

from __future__ import annotations

from features.engineering.database_utils import (
    ensure_public_table_columns_exist,
    ensure_public_tables_exist,
)
from features.engineering.logging_config import get_logger

logger = get_logger("pipeline_database")

REQUIRED_COLUMNS = {
    "cas_customer": ["cms_code_enc", "item_count"],
    "cms_complaint": ["cms_code_enc"],
    "cas_info": ["cms_code_enc"],
}


def validate_source_tables(engine) -> None:
    logger.info("Checking required source tables...")
    ensure_public_tables_exist(engine)
    logger.info("[OK] All required source tables found")

    logger.info(f"Validating columns in {len(REQUIRED_COLUMNS)} tables...")
    ensure_public_table_columns_exist(engine, REQUIRED_COLUMNS)
    logger.info("[OK] All required columns validated")
