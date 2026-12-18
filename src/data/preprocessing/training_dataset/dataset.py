"""Monthly cohorts for two-month PU training and out-of-time validation."""

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from settings.churn import NUMERIC_FEATURES

KEY = "cms_code_enc"
ORDERS = ["m3", "m2", "m1", "latest"]
logger = logging.getLogger(__name__)


@dataclass
class DatasetResult:
    x_train: pd.DataFrame
    y_train: pd.Series
    label_source: pd.Series
    x_eval: pd.DataFrame
    y_eval: pd.Series
    active_df: pd.DataFrame


def build_labels(frame: pd.DataFrame) -> pd.Series:
    """Keep missing customer-months unknown. Confirmations take priority."""
    orders = frame[ORDERS]
    if (orders < 0).any().any() or np.isinf(orders).any().any():
        raise ValueError("Invalid monthly order count")
    prior = orders.iloc[:, :3].sum(axis=1, min_count=3)
    latest = orders["latest"]
    drop = latest.notna() & prior.notna() & (latest * 6 < prior)
    source = pd.Series("unlabeled", index=frame.index)
    source.loc[drop] = "order_drop"
    source.loc[frame["label"].eq(0)] = "negative"
    source.loc[frame["label"].eq(1)] = "confirmed"
    return source


def load_features(engine: Engine, month: pd.Timestamp) -> pd.DataFrame:
    """Require a complete snapshot for customers with orders at cutoff."""
    start = month - pd.DateOffset(months=2)
    table = f"data_window.cus_feature_3m_{start:%y%m}_{month:%y%m}"
    columns = ", ".join(f"f.{column}" for column in NUMERIC_FEATURES)
    query = text(f"""
        SELECT a.cms_code_enc, f.window_size, {columns}
        FROM (
            SELECT DISTINCT cms_code_enc FROM public.cas_customer
            WHERE report_month >= :start AND report_month < :end AND item_count > 0
        ) a LEFT JOIN {table} f USING (cms_code_enc)
        ORDER BY a.cms_code_enc
    """)  # noqa: S608
    data = pd.read_sql(
        query, engine, params={"start": month, "end": month + pd.DateOffset(months=1)}
    )
    if (
        data.empty
        or data[KEY].isna().any()
        or data[KEY].duplicated().any()
        or not data.pop("window_size").eq(3).all()
    ):
        raise ValueError(f"Invalid or incomplete active cohort in {table}")
    data[NUMERIC_FEATURES] = data[NUMERIC_FEATURES].astype("float32")
    if np.isinf(data[NUMERIC_FEATURES]).any().any():
        raise ValueError(f"Infinite feature in {table}")
    return data


def load_labels(engine: Engine, months: pd.DatetimeIndex) -> pd.DataFrame:
    """Require a unique binary outcome per customer and source month."""
    labels = {}
    for month in months:
        table = f"label.label_{month:%y%m}"
        records = pd.read_sql(text(f"SELECT cms_code_enc, label FROM {table}"), engine)  # noqa: S608
        if (
            records.empty
            or records[KEY].isna().any()
            or records[KEY].duplicated().any()
            or not records["label"].isin([0, 1]).all()
        ):
            raise ValueError(f"Expected unique customers and binary labels in {table}")
        labels[month] = records.set_index(KEY)["label"]
    return pd.DataFrame(labels)


def run_dataset_pipeline(engine: Engine, as_of: pd.Timestamp, train_months: int) -> DatasetResult:
    """Reserve the latest two target months exclusively for validation."""
    if (
        pd.isna(as_of)
        or as_of.tz is not None
        or as_of.day != 1
        or as_of != as_of.normalize()
        or train_months < 1
    ):
        raise ValueError("Expected month start and positive train_months")
    validation = as_of - pd.DateOffset(months=2)
    cutoffs = pd.date_range(
        end=validation - pd.DateOffset(months=2), periods=train_months, freq="MS"
    )
    months = pd.date_range(cutoffs[0] - pd.DateOffset(months=1), as_of, freq="MS")
    params = {"start": months[0], "end": as_of + pd.DateOffset(months=1)}
    activity = pd.read_sql(
        text("""
        SELECT cms_code_enc, date_trunc('month', report_month) AS month,
               SUM(item_count) AS orders, bool_or(item_count IS NULL OR item_count < 0) AS invalid
        FROM public.cas_customer WHERE report_month >= :start AND report_month < :end
        GROUP BY 1, 2
    """),
        engine,
        params=params,
        parse_dates=["month"],
    )
    if (
        activity[KEY].isna().any()
        or set(activity["month"]) != set(months)
        or activity["invalid"].any()
    ):
        raise ValueError("Missing month, customer ID or invalid order count")
    labels = load_labels(engine, months[2:])
    counts = activity.pivot(index=KEY, columns="month", values="orders")
    windows = []
    for cutoff in [*cutoffs, validation]:
        features = load_features(engine, cutoff)
        dates = pd.date_range(cutoff - pd.DateOffset(months=1), periods=4, freq="MS")
        # At least one observed churn event makes the two-month outcome positive.
        actual = labels.loc[:, dates[-2:]].max(axis=1).reindex(features[KEY]).reset_index(drop=True)
        if cutoff == validation:
            observed = actual.notna()
            x_eval = features.loc[observed, NUMERIC_FEATURES]
            y_eval = actual.loc[observed].astype(int)
            if y_eval.nunique() != 2:
                raise ValueError("Validation requires actual labels 0 and 1")
        else:
            orders = counts.loc[:, dates].reindex(features[KEY]).reset_index(drop=True)
            orders.columns = ORDERS
            orders["label"] = actual
            source = build_labels(orders)
            logger.info("%s label sources %s", cutoff.date(), source.value_counts().to_dict())
            features["source"] = source
            windows.append(features.drop(columns=KEY))
    train = pd.concat(windows, ignore_index=True)
    source = train.pop("source")
    target = source.isin(["confirmed", "order_drop"]).astype("int8")
    return DatasetResult(train, target, source, x_eval, y_eval, load_features(engine, as_of))
