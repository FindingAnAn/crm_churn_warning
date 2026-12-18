"""Feature SQL and source column alignment."""

import re

import pytest

from features.engineering.aggregation.window.chunk_checkpoint import load_checkpoint
from features.engineering.aggregation.window.sql_builder import render_window_sqls
from settings.churn import NUMERIC_FEATURES


def test_model_snapshot_contract():
    ddl, sql = render_window_sqls(
        "data_window.cus_feature_3m_2611_2701",
        "2026-11-01",
        "2027-01-31",
        "2611",
        "2701",
        3,
        "data_window._window_source",
        "data_window._window_complaints",
        "data_window._window_bccp",
    )
    assert all(re.search(rf"\b{name}\b", ddl) for name in NUMERIC_FEATURES)
    assert "item_2m_ago" in sql
    assert "item_last" in sql
    assert "2702" not in sql


def test_corrupt_checkpoint_rejected(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("[]")
    with pytest.raises(ValueError):
        load_checkpoint(str(path), None)
