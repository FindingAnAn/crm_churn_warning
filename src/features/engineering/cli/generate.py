"""CLI entrypoint for engineering feature generation."""

import argparse
import os

from features.engineering.pipeline.pipeline import run

if __name__ == "__main__":
    month_chunk_default = int(os.getenv("STEP6_MONTH_CHUNK_SIZE", "2"))
    window_chunk_default = int(os.getenv("STEP6_WINDOW_GROUP_SIZE", "2"))
    checkpoint_default = os.getenv("STEP6_CHECKPOINT") or None

    parser = argparse.ArgumentParser(description="Generate churn prediction features")
    parser.add_argument("--start", default=None, help="Start date YYYY-MM-DD")
    parser.add_argument(
        "--end", default=None, help="End date YYYY-MM-DD (default: auto-detect from DB)"
    )
    parser.add_argument(
        "--month-chunk-size",
        type=int,
        default=month_chunk_default,
        help="Step 6 month chunk size (env: MONTH_CHUNK_SIZE)",
    )
    parser.add_argument(
        "--window-group-size",
        type=int,
        default=window_chunk_default,
        help="Step 6 window-size chunk (env: WINDOW_GROUP_SIZE)",
    )
    parser.add_argument(
        "--step6-checkpoint",
        default=checkpoint_default,
        help="Step 6 checkpoint path (env: CHECKPOINT)",
    )
    parser.add_argument("--resume-window-step6", action="store_true")
    run(parser.parse_args())
