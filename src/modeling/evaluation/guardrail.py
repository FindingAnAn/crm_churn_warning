"""Quality gates for the observed validation cohort."""

import math


def check_guardrail(
    metrics: dict, *, min_f2: float = 0.10, min_roc_auc: float = 0.05
) -> tuple[bool, str]:
    """Check both required metrics."""
    errors = []
    for key, name, minimum in [("f2", "F2", min_f2), ("roc_auc", "ROC-AUC", min_roc_auc)]:
        value = metrics[key]
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError(f"Invalid {key}")
        if value < minimum:
            errors.append(f"{name}={value:.4f} < {minimum}")
    return not errors, ", ".join(errors) if errors else "Guardrail passed"


def check_accept_reject(
    new_f2: float, prev_f2: float | None = None, *, eps: float = 1e-6
) -> tuple[bool, str]:
    """Accept the initial model or a strict F2 improvement."""
    if prev_f2 is None:
        return True, "accepted_no_previous"
    if new_f2 > prev_f2 + eps:
        return True, "accepted_f2_improved"
    return False, "rejected_f2_not_improved"
