"""Tests for evaluator — best_threshold_by_fbeta and metric computation."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from modeling.evaluation.evaluator import best_threshold_by_fbeta, evaluate_model


class TestBestThresholdByFbeta:
    """Tests for best_threshold_by_fbeta (pure numpy)."""

    def test_perfect_separation(self):
        """When classes perfectly separable, threshold should be between them."""
        y_true = np.array([0, 0, 0, 1, 1, 1])
        y_prob = np.array([0.1, 0.2, 0.3, 0.7, 0.8, 0.9])
        threshold = best_threshold_by_fbeta(y_true, y_prob)
        assert 0.3 <= threshold <= 0.7

    @pytest.mark.parametrize("label", [0, 1])
    def test_single_class_rejected(self, label):
        with pytest.raises(ValueError, match="both classes"):
            best_threshold_by_fbeta(np.array([label, label]), np.array([0.3, 0.7]))

    def test_threshold_on_imbalanced_data(self):
        """Threshold should give reasonable Fbeta on imbalanced data."""
        rng = np.random.RandomState(42)
        y_true = np.array([0] * 80 + [1] * 20)
        y_prob = np.where(y_true == 1, rng.uniform(0.4, 0.9, 100), rng.uniform(0.0, 0.5, 100))
        threshold = best_threshold_by_fbeta(y_true, y_prob)
        assert 0.1 <= threshold <= 0.9, f"Threshold {threshold} seems unreasonable"

    def test_two_samples(self):
        """Edge case: minimum viable input."""
        y_true = np.array([0, 1])
        y_prob = np.array([0.3, 0.7])
        threshold = best_threshold_by_fbeta(y_true, y_prob)
        assert isinstance(threshold, float)
        assert 0.0 <= threshold <= 1.0

    def test_returns_float(self):
        """Return type should always be float."""
        y_true = np.array([0, 1, 0, 1])
        y_prob = np.array([0.1, 0.9, 0.2, 0.8])
        result = best_threshold_by_fbeta(y_true, y_prob)
        assert isinstance(result, float)


def test_precision_first_validation() -> None:
    """The second positive comes after two false alerts."""
    ds = SimpleNamespace(x_eval=None, y_eval=pd.Series([1, 0, 0, 1]))
    model = SimpleNamespace(predict=lambda _: np.array([0.9, 0.8, 0.7, 0.6]))
    metrics = evaluate_model(model, ds)
    assert metrics["threshold"] == 0.9
    assert metrics["f05"] == pytest.approx(5 / 6)
    assert metrics["pr_auc"] == 0.75
