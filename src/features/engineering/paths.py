"""Dynamic path helpers for the engineering feature package."""

from __future__ import annotations

import os
from pathlib import Path

ENGINEERING_ROOT = Path(__file__).resolve().parent


def get_engineering_logs_dir() -> Path:
    """Return the engineering logs directory."""
    return Path(os.environ["LOGS_DIR"])


def get_engineering_sql_dir() -> Path:
    """Return the engineering SQL template directory."""
    return ENGINEERING_ROOT / "sql"
