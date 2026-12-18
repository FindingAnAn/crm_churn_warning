"""Scheduled or manual daily runner for feature generation."""

from types import SimpleNamespace

from features.engineering.pipeline.pipeline import run

if __name__ == "__main__":
    args = SimpleNamespace(
        start=None,
        end=None,
        month_chunk_size=2,
        window_group_size=2,
        resume_window_step6=False,
        step6_checkpoint=None,
    )
    run(args)
