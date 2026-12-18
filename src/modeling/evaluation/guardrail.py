"""Quality gates for the observed validation cohort."""

import math


def check_guardrail(
    metrics: dict, *, min_f05: float = 0.10, min_pr_auc: float = 0.05
) -> tuple[bool, str]:
    """Check both required metrics."""
    errors = []
    for key, name, minimum in [("f05", "F0.5", min_f05), ("pr_auc", "PR-AUC", min_pr_auc)]:
        value = metrics[key]
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError(f"Invalid {key}")
        if value < minimum:
            errors.append(f"{name}={value:.4f} < {minimum}")
    return not errors, ", ".join(errors) if errors else "Guardrail passed"


def check_accept_reject(
    new_f05: float, prev_f05: float | None = None, *, eps: float = 1e-6
) -> tuple[bool, str]:
    """Accept the initial model or a strict F0.5 improvement."""
    if prev_f05 is None:
        return True, "accepted_no_previous"
    if new_f05 > prev_f05 + eps:
        return True, "accepted_f05_improved"
    return False, "rejected_f05_not_improved"
