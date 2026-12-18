"""Train, validate, then publish accepted PU models only."""

from pathlib import Path

import pandas as pd
from sqlalchemy.engine import Engine

from data.preprocessing.training_dataset.dataset import run_dataset_pipeline
from modeling.artifacts import save_bundle
from modeling.config.best_config import (
    ensure_best_config_table,
    load_pu_baseline,
    upsert_best_config,
)
from modeling.config.model_config import ModelConfig
from modeling.evaluation.evaluator import evaluate_model
from modeling.evaluation.guardrail import check_accept_reject, check_guardrail
from modeling.serving.risk_table import ensure_risk_table, insert_predictions
from modeling.serving.scorer import compute_reasons, compute_score_stats, score_all
from modeling.training.trainer import train_model
from settings.churn import NUMERIC_FEATURES

MODEL_CODE = "churn_pu_20260912"


def run_churn_pipeline(
    engine: Engine, as_of: pd.Timestamp, train_months: int, model_dir: Path
) -> dict:
    """Stop before export if the candidate fails either gate."""
    config = ModelConfig()
    ds = run_dataset_pipeline(engine, as_of, train_months)
    model = train_model(ds, config)
    metrics = evaluate_model(model, ds)
    passed, message = check_guardrail(metrics, min_f05=config.min_f05, min_pr_auc=config.min_pr_auc)
    if not passed:
        raise ValueError(message)
    ensure_best_config_table(engine)
    month = int(as_of.strftime("%y%m"))
    previous = load_pu_baseline(engine, MODEL_CODE, month)
    accepted, rule = check_accept_reject(metrics["f05"], previous, eps=config.f05_improve_eps)
    if not accepted:
        return {"status": rule, "metrics": metrics}

    threshold = metrics["threshold"]
    scored = compute_reasons(score_all(model, ds, threshold), model)
    threshold = float(scored["threshold_used"].iat[0])
    stats = compute_score_stats(scored)
    metadata = {
        "feature_names": NUMERIC_FEATURES,
        "metrics": metrics,
        "threshold_used": threshold,
        "as_of": month,
        "label_counts": ds.label_source.value_counts().to_dict(),
        "bags": len(model.boosters),
        "train_months": train_months,
        "config": vars(config),
        "model_code": MODEL_CODE,
    }
    save_bundle(model_dir / MODEL_CODE / f"date={as_of.date()}", model, metadata=metadata)
    ensure_risk_table(engine)
    inserted = insert_predictions(
        engine, scored, threshold=threshold, window_end=month, w_star=3, horizon=2
    )
    upsert_best_config(
        engine,
        dict(
            as_of_month=month,
            horizon=2,
            best_k=3,
            use_static=False,
            best_threshold=threshold,
            best_spw=config.scale_pos_weight,
            metric_f05_val=metrics["f05"],
            metric_pr_auc_val=metrics["pr_auc"],
            val_month=int((as_of - pd.DateOffset(months=2)).strftime("%y%m")),
            target_month=month,
            notes=MODEL_CODE,
            is_accepted=True,
            prev_accepted_f05=previous,
            accept_rule=rule,
            accepted_at=pd.Timestamp.now(tz="UTC"),
        ),
    )
    return {"status": rule, "metrics": metrics, "score_stats": stats, "n_inserted": inserted}
