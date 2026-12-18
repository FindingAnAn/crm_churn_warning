"""Run the monthly churn pipeline with explicit environment configuration."""

import logging
import os
from pathlib import Path

import pandas as pd

from core.database import get_engine
from pipelines.churn.pipeline import run_churn_pipeline
from settings.database import PostgresConfig


def main() -> None:
    """Use the last closed month specified by the data owner."""
    logging.basicConfig(level=logging.INFO)
    cfg = PostgresConfig.from_env()
    cfg.validate()
    root = os.environ["CHURN_MODEL_DIR"].strip()
    if not root:
        raise ValueError("Empty CHURN_MODEL_DIR")
    engine = get_engine(cfg)
    summary = run_churn_pipeline(
        engine,
        pd.Timestamp(os.environ["CHURN_AS_OF"]),
        int(os.environ["CHURN_TRAIN_MONTHS"]),
        Path(root),
    )
    logging.info("Churn result %s", summary)


if __name__ == "__main__":
    main()
