from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import Engine


def ensure_best_config_table(engine: Engine) -> None:
    create_sql = """
    CREATE SCHEMA IF NOT EXISTS data_static;

    CREATE TABLE IF NOT EXISTS data_static.model_best_config (
        as_of_month       INT NOT NULL,
        horizon           INT NOT NULL,

        best_k            INT NOT NULL,
        use_static        BOOLEAN NOT NULL,

        best_threshold    DOUBLE PRECISION NOT NULL,
        best_spw          DOUBLE PRECISION NOT NULL,

        metric_f05_val     DOUBLE PRECISION,
        metric_pr_auc_val DOUBLE PRECISION,
        val_month         INT,
        target_month      INT,

        created_at        TIMESTAMP DEFAULT now(),
        notes            TEXT,

        -- production gating
        is_accepted       BOOLEAN NOT NULL DEFAULT TRUE,
        prev_accepted_f05  DOUBLE PRECISION,
        accept_rule       TEXT,
        accepted_at       TIMESTAMP,

        PRIMARY KEY (as_of_month, horizon)
    );
    """
    with engine.begin() as conn:
        for stmt in create_sql.strip().split(";"):
            s = stmt.strip()
            if s:
                conn.execute(text(s))

    # add new columns if table already existed
    alter_sql = """
    ALTER TABLE data_static.model_best_config
    ADD COLUMN IF NOT EXISTS metric_f05_val DOUBLE PRECISION;

    ALTER TABLE data_static.model_best_config
    ADD COLUMN IF NOT EXISTS metric_pr_auc_val DOUBLE PRECISION;

    ALTER TABLE data_static.model_best_config
    ADD COLUMN IF NOT EXISTS is_accepted BOOLEAN NOT NULL DEFAULT TRUE;


    ALTER TABLE data_static.model_best_config
    ADD COLUMN IF NOT EXISTS prev_accepted_f05 DOUBLE PRECISION;

    ALTER TABLE data_static.model_best_config
    ADD COLUMN IF NOT EXISTS accept_rule TEXT;

    ALTER TABLE data_static.model_best_config
    ADD COLUMN IF NOT EXISTS accepted_at TIMESTAMP;
    """
    with engine.begin() as conn:
        for stmt in alter_sql.strip().split(";"):
            s = stmt.strip()
            if s:
                conn.execute(text(s))


def upsert_best_config(engine: Engine, best_config: dict) -> None:
    upsert_sql = """
    INSERT INTO data_static.model_best_config (
        as_of_month, horizon,
        best_k, use_static,
        best_threshold, best_spw,
        metric_f05_val, metric_pr_auc_val, val_month, target_month,
        notes,
        is_accepted, prev_accepted_f05, accept_rule, accepted_at
    )
    VALUES (
        :as_of_month, :horizon,
        :best_k, :use_static,
        :best_threshold, :best_spw,
        :metric_f05_val, :metric_pr_auc_val, :val_month, :target_month,
        :notes,
        :is_accepted, :prev_accepted_f05, :accept_rule, :accepted_at
    )
    ON CONFLICT (as_of_month, horizon) DO UPDATE SET
        best_k=EXCLUDED.best_k,
        use_static=EXCLUDED.use_static,
        best_threshold=EXCLUDED.best_threshold,
        best_spw=EXCLUDED.best_spw,
        metric_f05_val=EXCLUDED.metric_f05_val,
        metric_pr_auc_val=EXCLUDED.metric_pr_auc_val,
        val_month=EXCLUDED.val_month,
        target_month=EXCLUDED.target_month,
        created_at=now(),
        notes=EXCLUDED.notes, is_accepted=EXCLUDED.is_accepted,
        prev_accepted_f05=EXCLUDED.prev_accepted_f05, accept_rule=EXCLUDED.accept_rule,
        accepted_at=EXCLUDED.accepted_at;
    """
    with engine.begin() as conn:
        conn.execute(text(upsert_sql), best_config)


def load_pu_baseline(engine: Engine, model_code: str, month: int) -> float | None:
    """Compare only accepted PU runs before this cutoff."""
    query = text("""
        SELECT metric_f05_val FROM data_static.model_best_config
        WHERE notes=:code AND horizon=2 AND is_accepted AND as_of_month<:month
        ORDER BY as_of_month DESC LIMIT 1
    """)
    with engine.connect() as conn:
        row = conn.execute(query, {"code": model_code, "month": month}).first()
    return None if row is None else float(row[0])
