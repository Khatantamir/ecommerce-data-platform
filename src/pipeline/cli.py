"""Pipeline entry point: extract → load → dbt build.

    python -m pipeline.cli run                    # everything
    python -m pipeline.cli run --until 2017-06    # replay history up to a month
    python -m pipeline.cli replay                 # month-by-month, like a scheduler
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path

import duckdb

from .extract import download
from .load import available_months, load

ROOT = Path(__file__).resolve().parents[2]
DBT_DIR = ROOT / "dbt"


def dbt(*args: str) -> None:
    cmd = ["dbt", *args, "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR)]
    logging.info("$ %s", " ".join(cmd))
    subprocess.run(cmd, check=True)


def run_once(db: Path, data_dir: Path, until: str | None, skip_download: bool) -> dict:
    if not skip_download:
        download(data_dir)
    t0 = time.perf_counter()
    with duckdb.connect(str(db)) as con:
        result = load(con, data_dir, until)
    t_load = time.perf_counter() - t0
    os.environ["WAREHOUSE_PATH"] = str(db)
    t0 = time.perf_counter()
    dbt("build")
    return {"batches": result.batches, "raw_rows": result.rows,
            "load_s": round(t_load, 2), "dbt_s": round(time.perf_counter() - t0, 2)}


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser(prog="pipeline")
    ap.add_argument("command", choices=["run", "replay"])
    ap.add_argument("--db", default=os.environ.get("WAREHOUSE_PATH", "warehouse.duckdb"))
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--until", help="last purchase month to load (YYYY-MM)")
    ap.add_argument("--skip-download", action="store_true")
    ap.add_argument("--stats", help="write run statistics JSON here")
    args = ap.parse_args(argv)
    db, data = Path(args.db), Path(args.data_dir)

    if args.command == "run":
        stats = [run_once(db, data, args.until, args.skip_download)]
    else:  # replay: one load + incremental dbt build per month
        if not args.skip_download:
            download(data)
        with duckdb.connect(str(db)) as con:
            months = available_months(con, data)
        stats = [run_once(db, data, m, True) for m in months
                 if args.until is None or m <= args.until]
    if args.stats:
        Path(args.stats).write_text(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
