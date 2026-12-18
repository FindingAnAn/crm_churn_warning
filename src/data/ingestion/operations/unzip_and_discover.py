# ops/unzip_and_discover.py
import shutil
import zipfile
from pathlib import Path

from core.logging import get_logger
from data.ingestion.adapters import FSConfig
from data.ingestion.operations.naming import (
    order_csvs_chronologically,
    parse_zip_and_decide_names,
)

logger = get_logger(__name__)


def unzip_and_discover(zip_path: Path, fs_cfg: FSConfig) -> dict:
    """
    Input:
      - zip_path: đường dẫn tới file ZIP (đang nằm trong incoming_dir, vd: churn_data)
      - fs_cfg: config filesystem (incoming_dir, saved_dir)

    Output: dict meta:
      {
        "base": "bccp_orderitem",
        "mode": "monthly" | "snapshot",
        "table_name": "bccp_orderitem_2501" hoặc "cas_customer",
        "month_folder": "bccp_orderitem_2501" hoặc "cas_customer_snapshot_DDMMYY",
        "extract_dir": <Path saved_data/bccp_orderitem/bccp_orderitem_2501>,
        "csv_files": [Path(...), ...]
      }

    CSV Format:
      - Monthly: tenbang_mmdd_mmdd_yyyy.csv (ví dụ: bccp_orderitem_0101_0131_2025.csv)
      - Snapshot: tenbang.csv (ví dụ: cas_customer.csv)

    Side-effect (đã sửa):
      - ZIP gốc vẫn nằm ở incoming_dir (churn_data).
      - Tạo 1 bản COPY ZIP ở saved_dir/<base>/<month_folder>/<zip_name> để unzip & xử lý.
      - Khi lỗi parse tên ZIP / unzip, COPY thêm 1 bản sang fail_data, KHÔNG move/xoá file gốc.
    """
    # 1) Decode tên ZIP -> meta
    try:
        meta = parse_zip_and_decide_names(zip_path)
    except ValueError as e:
        # ZIP name invalid -> copy ZIP vào fail_data, KHÔNG move
        fail_path = fs_cfg.fail_dir / zip_path.name
        fail_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(zip_path), str(fail_path))
        logger.error(f"ZIP name invalid: {zip_path.name} - copied to fail_data")
        logger.error(f"  Reason: {e}")
        raise RuntimeError(f"Invalid ZIP name: {zip_path.name}") from e

    base = meta["base"]
    month_folder = meta["month_folder"]
    mode = meta["mode"]

    # 2) Thư mục giải nén (trong saved_data)
    extract_dir = fs_cfg.saved_dir / base / month_folder
    extract_dir.mkdir(parents=True, exist_ok=True)

    # 3) COPY ZIP từ incoming_dir sang extract_dir (KHÔNG move/xoá zip_path)
    dest_zip = extract_dir / zip_path.name
    shutil.copy2(str(zip_path), str(dest_zip))
    logger.info(f"Copied ZIP from {zip_path.name} to {extract_dir}")

    # 4) Giải nén từ bản trong saved_data
    try:
        with zipfile.ZipFile(dest_zip, "r") as zf:
            csv_unsorted = []
            seen = set()
            for member in zf.infolist():
                if member.is_dir() or not member.filename.lower().endswith(".csv"):
                    continue
                target = (extract_dir / member.filename).resolve()
                if not target.is_relative_to(extract_dir.resolve()) or target in seen:
                    raise ValueError("Invalid or duplicate CSV path")
                seen.add(target)
                csv_unsorted.append(Path(zf.extract(member, extract_dir)))
        logger.info(f"Extracted {dest_zip.name} to {extract_dir}")
    except (OSError, zipfile.BadZipFile, RuntimeError) as e:
        # Unzip fail -> copy ZIP sang fail_data, KHÔNG move/xoá
        fail_path = fs_cfg.fail_dir / zip_path.name
        fail_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dest_zip, fail_path)
        logger.error(f"Failed to unzip {zip_path.name}: {e} - copied to fail_data")
        raise RuntimeError(f"Failed to unzip: {zip_path.name}") from e

    # 6) Đối với monthly mode: sắp CSV theo thời gian
    if mode == "monthly":
        csv_files = order_csvs_chronologically(
            csv_unsorted,
            expect_base=base,
            expect_year=meta["year"],
            expect_month=meta["month"],
        )
    else:
        # snapshot mode: sắp theo tên file
        csv_files = csv_unsorted

    return {
        **meta,
        "extract_dir": extract_dir,
        "csv_files": csv_files,
    }
