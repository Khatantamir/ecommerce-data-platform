"""Build the README charts and the data-quality summary from a finished warehouse.

    python scripts/make_report.py warehouse.duckdb
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path("reports")
INK, MUTED, ACCENT, BAD = "#1d3557", "#8d99ae", "#2a6f97", "#c44536"


def charts(con) -> None:
    rows = con.execute("select lateness, orders, avg_review, share_1_2_stars "
                       "from analytics.delivery_vs_review order by lateness").fetchall()
    labels = [r[0][2:] for r in rows]
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    bars = ax.bar(labels, [100 * r[3] for r in rows],
                  color=[ACCENT] + [BAD] * (len(rows) - 1))
    for b, r in zip(bars, rows):
        ax.annotate(f"{100 * r[3]:.0f}%\n★{r[2]:.1f} · n={r[1]:,}", (b.get_x() + b.get_width() / 2, b.get_height()),
                    ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_ylabel("Orders reviewed 1–2 ★ (%)")
    ax.set_ylim(0, 100)
    ax.set_title("1–2 star reviews by how late the order arrived", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "delivery_vs_review.png", dpi=150)

    rows = con.execute("""select strftime(purchased_at, '%Y-%m') m, count(*), sum(items_value)
        from core.fct_orders where order_status not in ('canceled','unavailable')
        and purchased_at >= '2017-01-01' and purchased_at < '2018-09-01'
        group by 1 order by 1""").fetchall()
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    ax.plot([r[0] for r in rows], [float(r[2]) / 1e6 for r in rows], "o-", color=ACCENT)
    ax.set_ylabel("Item revenue (R$ millions)")
    ax.set_title("Monthly revenue from fct_orders", fontsize=11)
    ax.tick_params(axis="x", rotation=60, labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "monthly_revenue.png", dpi=150)


def data_quality(run_results: Path) -> str:
    res = json.loads(run_results.read_text())["results"]
    tests = [r for r in res if r["unique_id"].startswith("test.")]
    lines = ["| Check | Status | Rows flagged |", "|---|---|---|"]
    for r in sorted(tests, key=lambda r: (r["status"] == "pass", r["unique_id"])):
        name = r["unique_id"].split(".")[2]
        if r["status"] != "pass" or name.startswith(("assert_", "warn_")):
            lines.append(f"| `{name}` | {r['status']} | {r.get('failures') or 0:,} |")
    summary = {s: sum(r["status"] == s for r in tests) for s in ("pass", "warn", "fail", "error")}
    head = (f"**{len(tests)} data tests:** {summary['pass']} pass, {summary['warn']} warn, "
            f"{summary['fail'] + summary['error']} fail.\n\n")
    return head + "\n".join(lines) + "\n"


def main(db: str = "warehouse.duckdb", run_results: str = "dbt/target/run_results.json") -> int:
    OUT.mkdir(exist_ok=True)
    with duckdb.connect(db, read_only=True) as con:
        charts(con)
    (OUT / "data_quality.md").write_text(data_quality(Path(run_results)))
    print((OUT / "data_quality.md").read_text())
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
