# E-commerce data platform: raw CSVs to a tested star schema

[![CI](https://github.com/Khatantamir/ecommerce-data-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Khatantamir/ecommerce-data-platform/actions/workflows/ci.yml)
[![Pipeline](https://github.com/Khatantamir/ecommerce-data-platform/actions/workflows/pipeline.yml/badge.svg)](https://github.com/Khatantamir/ecommerce-data-platform/actions/workflows/pipeline.yml)

A batch ELT pipeline over the real **Olist Brazilian e-commerce dataset**
(100k orders, 9 source tables, 1.55M rows). It extracts the source files with
checksum checks, loads them into DuckDB in monthly batches, and transforms them
with **dbt** into a star schema and analytics marts. **44 data tests** guard
every layer.

The interesting parts are the engineering guarantees, not the SQL:

- **Incremental = full, proven.** The item fact table is built incrementally,
  batch by batch. CI replays all 25 months one at a time and checks that the
  resulting warehouse is identical, row-hash for row-hash, to a one-shot build.
- **Nothing is silently lost.** Reconciliation tests prove the fact tables have
  exactly as many orders as the source and the same revenue to the cent. Joins
  can neither drop nor duplicate rows unnoticed.
- **Bad source data is surfaced, not hidden.** Real issues in the source are
  quarantined in a `dq` schema with row-level detail (see below), instead of
  being deleted or crashing the run.
- **Reproducible.** Source files are pinned by SHA-256, so a changed upstream
  file fails the pipeline. Batches are idempotent, and each batch commits or
  rolls back as a unit.

```mermaid
flowchart LR
    S[(Olist CSVs<br/>9 files)] -->|extract<br/>SHA-256 pinned| R
    subgraph DuckDB warehouse
      R[raw<br/>monthly batches<br/>+ lineage columns] --> ST[staging<br/>typed, cleaned, deduped]
      ST --> C[core<br/>fct_orders · fct_order_items<br/>dim_customers · dim_sellers<br/>dim_products · dim_date]
      C --> A[analytics<br/>cohorts · seller KPIs<br/>delivery vs review · categories]
      ST -. failing rows .-> DQ[dq<br/>data-quality failures]
      C -. failing rows .-> DQ
    end
```

## Results on the full dataset

| | |
|---|---|
| Source rows loaded | 1,550,922 across 9 tables |
| Full build (laptop CPU) | load 10.5 s + dbt build 9.8 s; 18 models, 44 tests |
| Month-by-month replay | 25 incremental runs, all tests green at every step, final warehouse identical to the full build |
| Data tests | 41 pass, 3 warn (known source issues), 0 fail |

### Data quality: what the tests found in the real source

| Check | Rows flagged | Handling |
|---|---|---|
| Orders paid a different amount than items + freight (delivered orders) | 363 | Kept, flagged `payment_mismatch` (vouchers / partial refunds) |
| Products with no category | 610 | Kept as `unknown`, flagged `category_missing` |
| Orders marked *delivered* with no delivery date | 8 | Kept, excluded from delivery metrics |
| Review IDs reused across orders, and orders with several reviews | 814 duplicate IDs | One review per order: the latest answered |
| Geolocation: 1M points for ~19k zip prefixes | — | Collapsed to one rounded centroid per prefix |
| Orders / revenue reconcile with raw · no delivery before purchase | 0 | Hard errors: the build fails if any row violates them |

### What the marts show

![Late delivery vs reviews](reports/delivery_vs_review.png)

- **Late delivery is where bad reviews concentrate.** Only 6.8% of delivered
  orders arrive late, but those orders account for 32% of all 1–2★ reviews.
  An on-time order gets a 1–2★ review 9% of the time. That rises to 68% when the
  order is 4–7 days late and 80% when it is 8–14 days late. This is
  correlational, but the step change is large.
- **Delivery estimates are very padded, yet still missed.** The median order
  arrives in 10 days against a median promise of 24. Late rates vary by
  destination, from 4.0% in Paraná and 4.5% in São Paulo to 12–14% in Rio de
  Janeiro, Bahia and Ceará. A per-region estimate would be fairer than a single
  padded one.
- **Almost nobody comes back.** 3.1% of customers ever place a second order,
  and month-1 cohort retention is 0.46%. Growth here is acquisition-driven.
  `analytics.customer_cohorts` is the table to watch if that changes.

![Monthly revenue](reports/monthly_revenue.png)

## Model layout

| Layer | Models | Notes |
|---|---|---|
| `raw` | 9 tables + `_load_log` | VARCHAR only; `_batch`, `_source_file`, `_loaded_at` on every row |
| `staging` | `stg_*` (views) | casts, renames, zip padding, review de-duplication, category translation |
| `core` | `fct_orders`, `fct_order_items` (incremental), `dim_customers`, `dim_sellers`, `dim_products`, `dim_date` | customer grain is `customer_unique_id`, because the source's `customer_id` is per order |
| `analytics` | `delivery_vs_review`, `customer_cohorts`, `seller_monthly_kpis`, `category_monthly` | business-facing tables |
| `dq` | one table per test | failing rows stored for inspection (`store_failures`) |

`fct_order_items` also computes seller-to-customer shipping distance with the
haversine formula. Its correlation with freight cost is 0.38: distance matters,
but weight and volume drive freight more.

## Run it

```bash
pip install -e ".[dev]"
pipeline run                      # download (~120 MB, cached) -> load -> dbt build
pipeline replay                   # same, one month at a time through the incremental models
python scripts/make_report.py warehouse.duckdb
pytest -q                         # unit tests + end-to-end dbt build on a fixture dataset
```

Explore the warehouse with any DuckDB client, for example
`duckdb warehouse.duckdb "select * from analytics.delivery_vs_review"`.

## Tests and CI

- **`ci.yml`** runs on every push and PR, on Python 3.11 and 3.12. It runs
  `dbt parse` and the pytest suite:
  - checksum rejection and caching
  - idempotent monthly batches, with child rows following their order's month
  - rollback of a failed batch
  - a **full dbt build on a 4-order fixture**, asserting business logic (late
    flag, review de-duplication, payment mismatch, customer grain, category
    fallback) and that the incremental path equals the full build
- **`pipeline.yml`** runs weekly and on changes. It runs the real pipeline on
  the full dataset, then the month-by-month replay, then the warehouse
  comparison. The data-quality table is posted to the job summary.

## Design notes

- **DuckDB + dbt** because the whole warehouse is 80 MB and builds in about 20
  seconds. The models use only standard SQL plus a few DuckDB functions
  (`arg_max`, `date_diff`), so moving to Postgres, BigQuery or Snowflake means
  changing the dbt adapter, not the modelling.
- **Raw is append-only and untyped.** Casting happens in staging, where it is
  tested, so a malformed value never blocks ingestion and can be traced back to
  its batch and file.
- **Float aggregation is rounded** (geolocation centroids). Parallel `avg()`
  over doubles is not bit-for-bit deterministic, and the incremental-equals-full
  check caught this.

## Limitations

- Olist's dataset is a static snapshot, so the monthly batches are a *replay*
  of history. Real late-arriving updates (an order's status changing after it
  was loaded) are handled by re-processing the latest batch
  (`delete+insert` with a one-batch look-back). A production source with
  frequent updates would need CDC or a wider look-back window.
- No orchestrator: the CLI plus a scheduled GitHub Actions workflow stand in for
  Airflow or Dagster. The `extract → load → dbt build` steps map one-to-one onto
  tasks.

Data: [Olist, work-at-olist-data](https://github.com/olist/work-at-olist-data)
(also published on Kaggle under CC BY-NC-SA 4.0). It is used here for
non-commercial demonstration and is downloaded at run time, not redistributed.
