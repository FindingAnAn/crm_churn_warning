"""Canonical source contracts and archive selection."""

import zipfile

import pytest

from data.ingestion.operations import unzip_and_discover
from data.ingestion.operations.copy_and_insert_to_production import TRANSFORM_DISPATCH
from data.ingestion.operations.data_transformations import SafeTypeCaster
from data.ingestion.scanner import select_archives
from data.validation.csv_schema import EXPECTED_HEADERS
from data.validation.table_schema import get_canonical_column_names, get_prod_table_ddl
from settings.paths import FSConfig


@pytest.mark.parametrize("base", EXPECTED_HEADERS)
def test_csv_columns_match_postgres(base):
    row = TRANSFORM_DISPATCH[base](dict.fromkeys(EXPECTED_HEADERS[base], ""))
    assert set(row) == set(get_canonical_column_names(base))
    ddl = get_prod_table_ddl(base, base)
    assert "DATETIME" not in ddl
    assert f'"public"."{base}"' in ddl


def test_invalid_number_fails():
    with pytest.raises(ValueError):
        SafeTypeCaster.to_int("12x")


def test_scan_and_extract_current_archive(tmp_path):
    fs = FSConfig(tmp_path, tmp_path / "saved", tmp_path / "failed")
    path = tmp_path / "cas_customer_update_011226.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("active.csv", "demo")
    assert select_archives([path], {}) == [path]
    assert select_archives([path], {path.name: path.stat().st_mtime}) == []
    result = unzip_and_discover(path, fs)
    assert [p.name for p in result["csv_files"]] == ["active.csv"]
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("updated.csv", "demo")
    result = unzip_and_discover(path, fs)
    assert [p.name for p in result["csv_files"]] == ["updated.csv"]
