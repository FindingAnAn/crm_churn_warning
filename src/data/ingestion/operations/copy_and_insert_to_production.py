"""Transform CSV rows and load production tables."""

from __future__ import annotations

import csv
from io import StringIO
from pathlib import Path
from typing import Any

from core.logging import get_logger
from data.ingestion.adapters import PostgresConfig, get_pg_conn
from data.ingestion.operations.data_transformations import (
    transform_bccp_orderitem_row,
    transform_cas_customer_row,
    transform_cas_info_row,
    transform_cms_complaint_row,
)
from data.validation.csv_schema import BATCH_ROWS, EXPECTED_HEADERS
from data.validation.table_schema import get_prod_table_ddl

logger = get_logger(__name__)


class CsvHeaderMismatchError(Exception):
    """
    Được raise khi header CSV (số lượng cột) không khớp với EXPECTED_HEADERS
    cho base tương ứng. Dùng để dừng ingest và đẩy file vào fail_ingest.
    """

    pass


TRANSFORM_DISPATCH = {
    "bccp_orderitem": transform_bccp_orderitem_row,
    "cms_complaint": transform_cms_complaint_row,
    "cas_customer": transform_cas_customer_row,
    "cas_info": transform_cas_info_row,
}


def get_csv_header(csv_file: Path) -> list[str]:
    """
    Đọc dòng đầu của CSV file để lấy header.
    Delimiter: ';', Encoding: utf-8-sig
    """
    with open(csv_file, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, delimiter=";")
        first_row = next(reader, None)
        if not first_row:
            raise ValueError(f"CSV file is empty: {csv_file}")
        return first_row


def copy_and_insert_to_production(
    meta: dict[str, Any],
    pg_cfg: PostgresConfig,
    *,
    zip_path: Path,
    batch_rows: int = BATCH_ROWS,
) -> int:
    """
    Read CSV files and insert directly into production table with data transformation.

    Supports 4 tables:
    - bccp_orderitem (monthly mode)
    - cms_complaint (monthly mode)
    - cas_customer (snapshot mode)
    - cas_info (snapshot mode)
    """
    base = meta["base"]
    table_name = meta["table_name"]  # vd: bccp_orderitem_2501, cas_customer
    csv_files: list[Path] = meta["csv_files"]
    mode = meta["mode"]
    prod_schema = "public"

    if not csv_files:
        raise ValueError("Empty CSV list")
    transform_func = TRANSFORM_DISPATCH[base]
    if batch_rows < 1:
        raise ValueError("batch_rows must be positive")
    prod_tbl = f'{prod_schema}."{table_name}"'

    # ===== Lấy header từ CSV file đầu tiên =====
    first_csv = csv_files[0]
    headers_raw = get_csv_header(first_csv)
    headers_raw = [h.strip() for h in headers_raw]
    logger.info(
        f"Read header from {first_csv.name}: {len(headers_raw)} columns (raw: {headers_raw[:5]}...)"
    )

    if headers_raw != EXPECTED_HEADERS[base]:
        raise CsvHeaderMismatchError(f"Unexpected column names or order for {base}")

    # ===== Kết nối DB =====
    conn = get_pg_conn(pg_cfg)
    conn.autocommit = False
    cur = conn.cursor()

    try:
        # 0) Đảm bảo schema production tồn tại
        cur.execute(f"CREATE SCHEMA IF NOT EXISTS {prod_schema};")
        logger.info(f"Ensured production schema: {prod_schema}")

        # 1) Tạo bảng production với ĐÚNG kiểu dữ liệu (INT, TIMESTAMPTZ, etc.)
        ddl = get_prod_table_ddl(base, table_name, prod_schema)
        cur.execute(ddl)
        if base == "cms_complaint":
            cur.execute(f"ALTER TABLE {prod_tbl} ADD COLUMN IF NOT EXISTS etl_date TIMESTAMP")

        # 2) TRUNCATE production nếu mode = snapshot
        if mode == "snapshot":
            cur.execute(f"TRUNCATE TABLE {prod_tbl};")
            logger.info(f"Truncated {prod_tbl} (snapshot mode)")

        # 3) Đọc CSV và transform data
        total_rows = 0
        for csv_file in csv_files:
            logger.info(f"Reading {csv_file.name}")

            with open(csv_file, encoding="utf-8-sig", newline="") as f:
                # CSV files sử dụng delimiter ';'
                delimiter = ";"
                reader = csv.DictReader(f, delimiter=delimiter)
                source_fields = [h.strip() for h in (reader.fieldnames or [])]
                if source_fields != headers_raw:
                    msg = (
                        f"Header mismatch in {csv_file.name}: "
                        f"expected {len(headers_raw)} columns (from first CSV), "
                        f"got {len(source_fields)} columns. "
                        f"All CSVs in ZIP must have same header structure."
                    )
                    logger.error(msg)
                    raise CsvHeaderMismatchError(msg)

                logger.debug(f"Processing: {len(source_fields)} columns from {csv_file.name}")

                # Buffer rows để batch insert
                rows_buffer: list[dict[str, Any]] = []
                for raw_row in reader:
                    if None in raw_row or None in raw_row.values():
                        raise ValueError(f"Invalid column count at line {reader.line_num}")
                    raw_row = {k.strip(): v for k, v in raw_row.items()}
                    transformed = transform_func(raw_row)
                    if transformed is None:
                        raise ValueError(
                            f"Invalid record in {csv_file.name}, line {reader.line_num}"
                        )
                    rows_buffer.append(transformed)

                    # Batch insert
                    if len(rows_buffer) >= batch_rows:
                        _bulk_insert_rows(cur, prod_tbl, rows_buffer)
                        total_rows += len(rows_buffer)
                        logger.info(f"[{base}] Inserted {total_rows:,} rows so far...")
                        rows_buffer = []

                # Insert remaining rows
                if rows_buffer:
                    _bulk_insert_rows(cur, prod_tbl, rows_buffer)
                    total_rows += len(rows_buffer)

        if total_rows == 0:
            raise ValueError(f"Empty input for {base}")
        cur.execute(f"ANALYZE {prod_tbl}")
        stat = zip_path.stat()
        cur.execute(
            """
            INSERT INTO ingest.ingest_log
                (zip_name,base,table_name,period_key_month,prod_schema,prod_rows,
                 file_size,file_mtime,status)
            VALUES (%s,%s,%s,%s,'public',%s,%s,%s,'success')
        """,
            (
                zip_path.name,
                base,
                table_name,
                meta.get("period_key_month"),
                total_rows,
                stat.st_size,
                stat.st_mtime,
            ),
        )
        # Commit rows and the corresponding success marker together.
        conn.commit()
        return total_rows

    finally:
        cur.close()
        conn.close()


def _bulk_insert_rows(cur, prod_tbl: str, rows: list[dict[str, Any]]) -> None:
    """
    Insert rows vào production table bằng COPY FROM với StringIO.
    Nhanh hơn executemany() rất nhiều lần.
    """
    if not rows:
        return

    columns = list(rows[0].keys())
    col_str = ", ".join([f'"{col}"' for col in columns])

    # Tạo CSV data trong memory
    buffer = StringIO()

    for row in rows:
        line_values = []
        for col in columns:
            val = row[col]
            if val is None:
                line_values.append("\\N")  # PostgreSQL NULL marker
            else:
                # Escape special characters for COPY
                val_str = (
                    str(val)
                    .replace("\\", "\\\\")
                    .replace("\t", "\\t")
                    .replace("\n", "\\n")
                    .replace("\r", "\\r")
                )
                line_values.append(val_str)
        buffer.write("\t".join(line_values) + "\n")

    buffer.seek(0)

    cur.copy_expert(
        f"COPY {prod_tbl} ({col_str}) FROM STDIN WITH (FORMAT TEXT, NULL '\\N')", buffer
    )
