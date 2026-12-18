"""Filesystem adapter for incoming ZIP data."""

import re
from pathlib import Path

from settings.paths import FSConfig

# Regex tên ZIP:
ZIP_RE = re.compile(
    r"(?P<base>[A-Za-z_][A-Za-z0-9_]*)_(?P<yymm>\d{4})\.zip$"
    r"|(?P<base_update>[A-Za-z_][A-Za-z0-9_]*)_update_(?P<update_ddmmyy>\d{6})\.zip$"
    r"|(?P<base_snapshot>[A-Za-z_][A-Za-z0-9_]*)_(?P<ddmmyy>\d{6})\.zip$",
    re.IGNORECASE,
)


def list_zip_files(src: Path | FSConfig) -> list[Path]:
    """Trả về list các file ZIP trong incoming_dir, lọc theo pattern."""
    if isinstance(src, FSConfig):
        incoming_dir = src.incoming_dir
    else:
        incoming_dir = src

    if not incoming_dir.is_dir():
        raise FileNotFoundError(incoming_dir)
    return sorted(incoming_dir.glob("*.zip"))
