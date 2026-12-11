import hashlib
import os
import subprocess
from pathlib import Path

import duckdb
import pytest

from pipeline import extract
from pipeline.load import available_months, load

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- extract
class FakeResponse:
    def __init__(self, body: bytes):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self):
        pass

    def iter_content(self, n):
        yield self.body


class FakeSession:
    def __init__(self, files):
        self.files, self.calls = files, 0

    def get(self, url, **kw):
        self.calls += 1
        return FakeResponse(self.files[url.rsplit("/", 1)[1]])


def test_download_verifies_checksum_and_caches(tmp_path):
    body = b"a,b\n1,2\n"
    manifest = {"f": {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}
    s = FakeSession({"f.csv": body})
    paths = extract.download(tmp_path, "http://x", manifest, s)
    assert paths["f"].read_bytes() == body
    extract.download(tmp_path, "http://x", manifest, s)
    assert s.calls == 1  # cached and re-verified, not re-downloaded


def test_download_rejects_tampered_file(tmp_path):
    manifest = {"f": {"sha256": "0" * 64, "bytes": 3}}
    with pytest.raises(extract.ChecksumError):
        extract.download(tmp_path, "http://x", manifest, FakeSession({"f.csv": b"bad"}))
    assert not (tmp_path / "f.csv").exists() and not (tmp_path / "f.part").exists()


# ---------------------------------------------------------------- load
def test_batches_are_loaded_once_by_purchase_month(data_dir):
    con = duckdb.connect()
    assert available_months(con, data_dir) == ["2017-01", "2017-02"]

    r1 = load(con, data_dir, until="2017-01")
    assert r1.batches == ["2017-01"] and r1.rows["orders"] == 2
    # child rows follow their order's month (o2's two payments and reviews too)
    assert r1.rows["order_items"] == 3 and r1.rows["order_payments"] == 3

    r2 = load(con, data_dir)
    assert r2.batches == ["2017-02"] and r2.rows["orders"] == 4

    r3 = load(con, data_dir)  # idempotent re-run
    assert r3.batches == [] and r3.rows["orders"] == 4
    assert con.execute("select count(*) from raw.customers").fetchone()[0] == 4


def test_failed_batch_is_rolled_back(data_dir):
    con = duckdb.connect()
    load(con, data_dir, until="2017-01")
    (data_dir / "olist_order_items_dataset.csv").write_text("broken\n")  # column mismatch
    with pytest.raises(duckdb.Error):
        load(con, data_dir)
    assert con.execute("select count(*) from raw.orders").fetchone()[0] == 2
    assert [r[0] for r in con.execute("select batch from raw._load_log").fetchall()] == ["2017-01"]


# ---------------------------------------------------------------- end to end
def _dbt(db: Path, *args):
    env = {**os.environ, "WAREHOUSE_PATH": str(db), "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"}
    return subprocess.run(["dbt", *args, "--project-dir", str(ROOT / "dbt"),
                           "--profiles-dir", str(ROOT / "dbt"), "--target-path",
                           str(db.parent / "target")], env=env, capture_output=True, text=True)


@pytest.mark.e2e
def test_dbt_build_on_fixture_and_incremental_equals_full(data_dir, tmp_path):
    full, inc = tmp_path / "full.duckdb", tmp_path / "inc.duckdb"
    with duckdb.connect(str(full)) as con:
        load(con, data_dir)
    out = _dbt(full, "build")
    assert out.returncode == 0, out.stdout[-3000:]

    for month in ("2017-01", "2017-02"):  # month-by-month incremental path
        with duckdb.connect(str(inc)) as con:
            load(con, data_dir, until=month)
        out = _dbt(inc, "build")
        assert out.returncode == 0, out.stdout[-3000:]

    def snap(db, sql):
        with duckdb.connect(str(db), read_only=True) as con:
            return con.execute(sql).fetchall()

    q = "select * from core.fct_order_items order by order_item_key"
    assert snap(full, q) == snap(inc, q)

    orders = {r[0]: r for r in snap(full, "select order_id, payment_mismatch, is_late, review_score, "
                                          "delivery_days from core.fct_orders")}
    assert orders["o1"][1:] == (False, False, 5, 5)
    assert orders["o2"][1:] == (False, True, 1, 26)   # late; latest of two reviews kept
    assert orders["o3"][1] is True                      # paid 50.00 for 58.00
    cust = snap(full, "select customer_unique_id, lifetime_orders from core.dim_customers order by 1")
    assert cust == [("u1", 2), ("u2", 1), ("u3", 1)]
    assert snap(full, "select category from core.dim_products order by product_id") == \
        [("health_beauty",), ("unknown",)]
