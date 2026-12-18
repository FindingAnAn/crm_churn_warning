"""Scorer — predict churn probabilities on all active customers."""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from data.preprocessing.training_dataset.dataset import DatasetResult
from modeling.training.trainer import PUEnsemble

logger = logging.getLogger(__name__)


def score_all(
    model: PUEnsemble,
    ds: DatasetResult,
    threshold: float,
) -> pd.DataFrame:
    """Keep the stricter of the validation cutoff and the top-decile cutoff."""
    y_prob = model.predict(ds.active_df[ds.x_train.columns])
    if not np.isfinite(y_prob).all() or not len(y_prob):
        raise ValueError("Missing or invalid PU scores")
    threshold = max(threshold, float(np.quantile(y_prob, 0.9)))
    scored = ds.active_df.copy()
    scored["threshold_used"] = threshold
    scored["churn_probability"] = y_prob
    scored["churn_flag"] = (y_prob >= threshold).astype(int)

    logger.info(
        "Scored %d customers: threshold=%.4f, flagged=%d (%.1f%%)",
        len(scored),
        threshold,
        int(scored["churn_flag"].sum()),
        scored["churn_flag"].mean() * 100,
    )
    return scored


def compute_score_stats(scored_df: pd.DataFrame) -> dict:
    """Compute score distribution statistics.

    Args:
        scored_df: DataFrame with 'churn_probability' column.

    Returns:
        Dict with mean, p50, p90, p99, risk_count, active_count, risk_ratio.
    """
    probs = scored_df["churn_probability"].dropna().values

    if len(probs) != len(scored_df) or not len(probs):
        raise ValueError("Missing scores")
    risk_count = int(scored_df["churn_flag"].sum())
    active_count = len(scored_df)

    return {
        "mean": float(np.mean(probs)),
        "p50": float(np.quantile(probs, 0.50)),
        "p90": float(np.quantile(probs, 0.90)),
        "p99": float(np.quantile(probs, 0.99)),
        "risk_count": risk_count,
        "active_count": active_count,
        "risk_ratio": risk_count / active_count,
    }


def compute_reasons(
    scored_df: pd.DataFrame,
    model: PUEnsemble,
    *,
    top_n: int = 3,
) -> pd.DataFrame:
    """Compute top-N feature-based reasons for flagged customers.

    Uses global feature importance (gain) to pick most influential features,
    then labels based on whether each feature is above/below population median.

    Args:
        scored_df: Scored DataFrame with feature columns.
        model: Trained model for feature importance.
        top_n: Number of reasons per customer.

    Returns:
        scored_df with reason_1, reason_2, ..., reason_N columns added.
    """
    importance = model.get_score(importance_type="gain")
    sorted_feats = sorted(importance.items(), key=lambda x: x[1], reverse=True)
    top_feats = [f for f, _ in sorted_feats[:top_n]]

    result = scored_df.copy()
    for i, feat in enumerate(top_feats, start=1):
        col_name = f"reason_{i}"
        values = result[feat]
        result[col_name] = pd.Series(
            np.where(values > values.median(), f"High {feat}", f"Low {feat}"), index=result.index
        ).where(values.notna(), None)

    logger.info("Reasons computed using top-%d features: %s", top_n, top_feats)
    return result
