"""Process one ZIP without masking validation or storage failures."""

import shutil
from pathlib import Path

from data.ingestion.adapters import FSConfig, PostgresConfig
from data.ingestion.operations import copy_and_insert_to_production, unzip_and_discover


def ingest_zip_job(zip_path: Path, fs_cfg: FSConfig, pg_cfg: PostgresConfig) -> int:
    """Archive the failed input and propagate the original error."""
    meta = unzip_and_discover(zip_path, fs_cfg)
    completed = False
    try:
        count = copy_and_insert_to_production(meta, pg_cfg, zip_path=zip_path)
        completed = True
        return count
    finally:
        if not completed:
            fs_cfg.fail_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(zip_path, fs_cfg.fail_dir / zip_path.name)
