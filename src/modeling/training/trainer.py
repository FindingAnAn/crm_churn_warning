"""Bagging PU with one balanced sample per booster."""

from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
import pandas as pd
import xgboost as xgb

from data.preprocessing.training_dataset.dataset import DatasetResult
from modeling.config.model_config import ModelConfig


@dataclass
class PUEnsemble:
    boosters: list[xgb.Booster]

    def predict(self, features: pd.DataFrame) -> np.ndarray:
        """Return mean ranking score across bags."""
        matrix = xgb.DMatrix(features)
        return np.mean([model.predict(matrix) for model in self.boosters], axis=0)

    def get_score(self, importance_type: str) -> dict[str, float]:
        """Average global importance over all bags."""
        scores = [model.get_score(importance_type=importance_type) for model in self.boosters]
        if not any(scores):
            raise ValueError("No splits in PU ensemble")
        return pd.DataFrame(scores).sum().div(len(scores)).to_dict()


def iter_bags(labels: pd.Series, source: pd.Series, config: ModelConfig) -> Iterator[np.ndarray]:
    """Cover every zero at least once while balancing each PU training bag."""
    if not labels.index.equals(source.index) or not labels.isin([0, 1]).all():
        raise ValueError("Expected aligned binary labels")
    if (
        not source.isin(["confirmed", "order_drop", "negative", "unlabeled"]).all()
        or not (labels.eq(1) == source.isin(["confirmed", "order_drop"])).all()
    ):
        raise ValueError("Inconsistent label source")
    p = np.flatnonzero(labels.eq(1))
    u = np.flatnonzero(source.eq("unlabeled"))
    n = np.flatnonzero(source.eq("negative"))
    if min(len(p), len(u)) == 0:
        raise ValueError("PU requires both positives and unlabeled customers")
    rng = np.random.default_rng(config.random_state)
    # Shuffle without replacement within a cycle to cover the entire U population.
    pool = rng.permutation(np.concatenate([n, u]))
    bags = max(config.n_bags, (len(pool) + len(p) - 1) // len(p))
    for bag in range(bags):
        start = bag * len(p) % len(pool)
        if start == 0 and bag:
            rng.shuffle(pool)
        controls = np.take(pool, np.arange(start, start + len(p)), mode="wrap")
        yield np.concatenate([p, controls])


def train_model(ds: DatasetResult, config: ModelConfig) -> PUEnsemble:
    """Fit balanced boosters with explicit y=0 for sampled U."""
    config.validate()
    if not ds.x_train.index.equals(ds.y_train.index):
        raise ValueError("Feature and label indices differ")
    models = []
    for bag, rows in enumerate(iter_bags(ds.y_train, ds.label_source, config)):
        matrix = xgb.DMatrix(ds.x_train.iloc[rows], label=ds.y_train.iloc[rows])
        params = config.to_xgb_params()
        params["seed"] = config.random_state + bag
        models.append(xgb.train(params, matrix, num_boost_round=config.n_estimators))
    return PUEnsemble(models)
