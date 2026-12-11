"""Prove the incremental path is correct: a warehouse built month-by-month
(replay) must contain exactly the same core tables as a one-shot full build.

    python scripts/compare_warehouses.py full.duckdb replay.duckdb
"""
import sys

import duckdb

TABLES = ["core.fct_orders", "core.fct_order_items", "core.dim_customers",
          "core.dim_products", "core.dim_sellers", "analytics.customer_cohorts",
          "analytics.seller_monthly_kpis", "analytics.delivery_vs_review"]


def fingerprint(db: str, table: str) -> tuple[int, int]:
    with duckdb.connect(db, read_only=True) as con:
        # order-independent content hash of every row
        return con.execute(f"select count(*), coalesce(sum(hash(t)), 0) from {table} t").fetchone()


def main(a: str, b: str) -> int:
    bad = 0
    for t in TABLES:
        fa, fb = fingerprint(a, t), fingerprint(b, t)
        ok = fa == fb
        bad += not ok
        print(f"{'OK ' if ok else 'DIFF'} {t:34s} rows={fa[0]:>7} {'' if ok else f'vs {fb[0]}'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
