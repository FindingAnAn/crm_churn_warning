"""Select the latest snapshot and missing or refreshed monthly archives."""

from contextlib import closing
from pathlib import Path

from core.logging import get_logger
from data.ingestion.adapters import FSConfig, PostgresConfig, get_pg_conn, list_zip_files
from data.ingestion.jobs.ingest_zip_job import ingest_zip_job
from data.ingestion.operations.naming import parse_zip_and_decide_names

logger = get_logger(__name__)


def select_archives(paths: list[Path], logged: dict[str, float]) -> list[Path]:
    """Compare modification times for snapshots and the two latest monthly files."""
    snapshots = {}
    monthly = {}
    for path in paths:
        meta = parse_zip_and_decide_names(path)
        base = meta["base"]
        if meta["mode"] == "snapshot":
            snapshots.setdefault(base, []).append((meta["period_key"], path))
        else:
            monthly.setdefault(base, []).append((meta["yymm"], path))
    candidates = [max(group)[1] for group in snapshots.values()]
    for group in monthly.values():
        for index, (_, path) in enumerate(sorted(group, reverse=True)):
            if index < 2 or path.name not in logged:
                candidates.append(path)
    return [
        path
        for path in candidates
        if path.name not in logged or path.stat().st_mtime != logged[path.name]
    ]


def run_once_scan() -> None:
    """Load new archives using one read of the ingestion log."""
    fs = FSConfig.from_env()
    db = PostgresConfig.from_env()
    paths = list_zip_files(fs.incoming_dir)
    with closing(get_pg_conn(db)) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT ON (zip_name) zip_name,file_mtime
            FROM ingest.ingest_log WHERE status='success' AND zip_name=ANY(%s)
            ORDER BY zip_name,finished_at DESC,id DESC
        """,
            ([p.name for p in paths],),
        )
        logged = {name: float(mtime) for name, mtime in cur}
    for path in select_archives(paths, logged):
        rows = ingest_zip_job(path, fs, db)
        logger.info("Loaded %s rows from %s", rows, path.name)


if __name__ == "__main__":
    run_once_scan()
