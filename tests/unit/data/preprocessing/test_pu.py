"""Exercise the monthly contract and actual XGBoost training on synthetic data."""

import numpy as np
import pandas as pd
import pytest

from data.preprocessing.training_dataset import dataset
from data.preprocessing.training_dataset.dataset import (
    KEY,
    ORDERS,
    build_labels,
    run_dataset_pipeline,
)
from modeling.artifacts import load_bundle, save_bundle
from modeling.config.model_config import ModelConfig
from modeling.evaluation.evaluator import evaluate_model
from modeling.serving.scorer import score_all
from modeling.training.trainer import iter_bags, train_model
from pipelines.churn import pipeline
from settings.churn import NUMERIC_FEATURES


def test_strict_threshold_missing_and_priority():
    frame = pd.DataFrame(
        [
            [10, 10, 10, 4, None],
            [10, 10, 10, 5, None],
            [0, 0, 0, 0, None],
            [10, 10, None, 1, None],
            [10, 10, 10, None, None],
            [10, 10, 10, 0, 0],
            [10, 10, 10, 100, 1],
            [10, 10, 10, 0, None],
        ],
        columns=[*ORDERS, "label"],
    )
    assert build_labels(frame).tolist() == [
        "order_drop",
        "unlabeled",
        "unlabeled",
        "unlabeled",
        "unlabeled",
        "negative",
        "confirmed",
        "order_drop",
    ]
    frame.loc[0, "latest"] = -1
    with pytest.raises(ValueError, match="order count"):
        build_labels(frame)


@pytest.mark.parametrize("values", [[0, 2], [1, None], [1, 1]])
def test_reject_invalid_source(monkeypatch, values):
    bad = pd.DataFrame({KEY: ["a", "a" if values == [1, 1] else "b"], "label": values})
    monkeypatch.setattr(pd, "read_sql", lambda *args: bad)
    with pytest.raises(ValueError, match="label_2612"):
        dataset.load_labels(None, pd.date_range("2026-12-01", periods=1))


def test_monthly_pipeline(monkeypatch, tmp_path):
    ids = list(range(120))
    calls = []

    def read_sql(query, engine, **kwargs):
        sql = str(query)
        if "date_trunc" in sql:
            return pd.DataFrame(
                [
                    (i, date, 1 if date.month == 10 and i < 40 else 10, False)
                    for date in pd.date_range("2026-07-01", "2026-12-01", freq="MS")
                    for i in ids
                ],
                columns=[KEY, "month", "orders", "invalid"],
            )
        if "label.label_" in sql:
            calls.append(sql[-4:])
            if sql.endswith("2611") or sql.endswith("2612"):
                return pd.DataFrame({KEY: [0, 80, 100], "label": [1, 0, 1]})
            return pd.DataFrame({KEY: [0, 1, 50], "label": [0, 1, 1]})
        calls.append(sql.split("cus_feature_3m_")[1][:9])
        return pd.DataFrame({KEY: ids, "window_size": 3, **{f: ids for f in NUMERIC_FEATURES}})

    monkeypatch.setattr(pd, "read_sql", read_sql)
    ds = run_dataset_pipeline(None, pd.Timestamp("2026-12-01"), 1)
    assert calls == ["2609", "2610", "2611", "2612", "2606_2608", "2608_2610", "2610_2612"]
    assert ds.label_source.iloc[[0, 1, 2, 100]].tolist() == [
        "negative",
        "confirmed",
        "order_drop",
        "unlabeled",
    ]
    assert ds.y_train.iloc[[0, 1, 2, 100]].tolist() == [0, 1, 1, 0]
    assert ds.y_eval.tolist() == [1, 0, 1]
    assert list(ds.x_train) == NUMERIC_FEATURES
    config = ModelConfig(n_bags=2, n_estimators=5, min_child_weight=1)
    bags = list(iter_bags(ds.y_train, ds.label_source, config))
    assert set(np.concatenate(bags)) == set(ids)
    assert all(ds.y_train.iloc[bag].mean() == 0.5 for bag in bags)
    model = train_model(ds, config)
    metrics = evaluate_model(model, ds)
    save_bundle(tmp_path, model, metadata=metrics)
    loaded, meta = load_bundle(tmp_path)
    scores = score_all(loaded, ds, meta["threshold"])
    assert scores["churn_probability"].between(0, 1).all()
    assert len(scores) == len(ids)

    # Exercise publishing decisions without connecting to a database.
    exported = []
    monkeypatch.setattr(pipeline, "run_dataset_pipeline", lambda *args: ds)
    monkeypatch.setattr(pipeline, "ModelConfig", lambda: config)
    monkeypatch.setattr(pipeline, "train_model", lambda *args: model)
    monkeypatch.setattr(pipeline, "ensure_best_config_table", lambda engine: None)
    monkeypatch.setattr(pipeline, "ensure_risk_table", lambda engine: None)
    monkeypatch.setattr(pipeline, "load_pu_baseline", lambda *args: None)
    monkeypatch.setattr(pipeline, "upsert_best_config", lambda engine, data: exported.append(data))
    monkeypatch.setattr(
        pipeline, "insert_predictions", lambda engine, df, **kw: int(df["churn_flag"].sum())
    )
    result = pipeline.run_churn_pipeline(None, pd.Timestamp("2026-12-01"), 1, tmp_path)
    assert result["status"] == "accepted_no_previous"
    assert exported[0]["metric_f05_val"] == metrics["f05"]
    assert exported[0]["metric_pr_auc_val"] == metrics["pr_auc"]
    assert exported[0]["best_threshold"] == scores["threshold_used"].iat[0]
    monkeypatch.setattr(pipeline, "load_pu_baseline", lambda *args: 1.0)
    result = pipeline.run_churn_pipeline(None, pd.Timestamp("2026-12-01"), 1, tmp_path)
    assert result["status"] == "rejected_f05_not_improved"
    assert len(exported) == 1
