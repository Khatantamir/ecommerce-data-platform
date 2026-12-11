"""Load: land source CSVs in the ``raw`` schema of a DuckDB warehouse.

Transactional tables (orders, items, payments, reviews) are loaded in
**monthly batches by order purchase month**, the way a production system
receives new data over time. Each batch is recorded in ``raw._load_log`` and
is loaded at most once (idempotent re-runs). Reference tables (customers,
sellers, products, geolocation, category names) are fully refreshed.

Every raw row carries lineage columns: ``_batch`` (purchase month or
``full``), ``_source_file`` and ``_loaded_at``.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import duckdb

log = logging.getLogger(__name__)

REFERENCE = {
    "customers": "olist_customers_dataset",
    "sellers": "olist_sellers_dataset",
    "products": "olist_products_dataset",
    "geolocation": "olist_geolocation_dataset",
    "category_translation": "product_category_name_translation",
}
# child tables follow the purchase month of their parent order
CHILDREN = {
    "order_items": "olist_order_items_dataset",
    "order_payments": "olist_order_payments_dataset",
    "order_reviews": "olist_order_reviews_dataset",
}
ORDERS = "olist_orders_dataset"


@dataclass
class LoadResult:
    batches: list[str]
    rows: dict[str, int]


def _read(path: Path) -> str:
    # all_varchar: raw layer keeps source values untouched; typing happens in
    # dbt staging where casts are tested.
    return f"read_csv('{path.as_posix()}', header=true, all_varchar=true)"


def _init(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("create schema if not exists raw")
    con.execute("""create table if not exists raw._load_log (
        batch varchar primary key, orders integer, loaded_at timestamp)""")


def available_months(con, data_dir: Path) -> list[str]:
    rows = con.execute(f"""
        select distinct substr(order_purchase_timestamp, 1, 7) as m
        from {_read(data_dir / f'{ORDERS}.csv')} order by m""").fetchall()
    return [r[0] for r in rows]


def load(con: duckdb.DuckDBPyConnection, data_dir: Path,
         until: str | None = None) -> LoadResult:
    """Load all not-yet-loaded months up to and including ``until`` (YYYY-MM)."""
    data_dir = Path(data_dir)
    _init(con)

    for table, name in REFERENCE.items():
        con.execute(f"""create or replace table raw.{table} as
            select *, 'full' as _batch, '{name}.csv' as _source_file,
                   current_timestamp as _loaded_at
            from {_read(data_dir / f'{name}.csv')}""")

    done = {r[0] for r in con.execute("select batch from raw._load_log").fetchall()}
    todo = [m for m in available_months(con, data_dir)
            if m not in done and (until is None or m <= until)]

    orders_src = _read(data_dir / f"{ORDERS}.csv")
    first = not con.execute("""select count(*) from information_schema.tables
        where table_schema = 'raw' and table_name = 'orders'""").fetchone()[0]
    if first:
        con.execute(f"""create table raw.orders as select *, ''::varchar as _batch,
            ''::varchar as _source_file, current_timestamp as _loaded_at
            from {orders_src} limit 0""")
        for table, name in CHILDREN.items():
            con.execute(f"""create table raw.{table} as select *, ''::varchar as _batch,
                ''::varchar as _source_file, current_timestamp as _loaded_at
                from {_read(data_dir / f'{name}.csv')} limit 0""")

    for month in todo:
        con.execute("begin")
        try:
            con.execute(f"""insert into raw.orders
                select *, '{month}', '{ORDERS}.csv', current_timestamp from {orders_src}
                where substr(order_purchase_timestamp, 1, 7) = '{month}'""")
            n = con.execute(f"select count(*) from raw.orders where _batch = '{month}'").fetchone()[0]
            for table, name in CHILDREN.items():
                con.execute(f"""insert into raw.{table}
                    select c.*, '{month}', '{name}.csv', current_timestamp
                    from {_read(data_dir / f'{name}.csv')} c
                    where c.order_id in (select order_id from raw.orders where _batch = '{month}')""")
            con.execute("insert into raw._load_log values (?, ?, current_timestamp)", [month, n])
            con.execute("commit")
        except Exception:
            con.execute("rollback")
            raise
        log.info("loaded batch %s (%d orders)", month, n)

    rows = {t: con.execute(f"select count(*) from raw.{t}").fetchone()[0]
            for t in ["orders", *CHILDREN, *REFERENCE]}
    return LoadResult(todo, rows)
