"""python -m ga4shop.pipeline [--skip-build] : build the BigQuery layers, test them, download the marts.

Layers (sql/): 01-02 staging -> 03-04 intermediate -> 05-06 marts. Tests: sql/tests/data_tests.sql.
Marts land in data/marts/*.parquet (committed as a snapshot, so the analysis runs without BigQuery). Test results land in
results/data_quality.csv (committed).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from .bq import ROOT, Warehouse

SQL = ROOT / "sql"
MARTS = ROOT / "data" / "marts"
RESULTS = ROOT / "results"


def build(wh: Warehouse) -> None:
    for f in sorted(SQL.glob("[0-9][0-9]_*.sql")):
        print(f"build  {f.stem}")
        wh.run(f.stem, f.read_text(encoding="utf-8"))


def test(wh: Warehouse) -> pd.DataFrame:
    rows = [dict(r) for r in wh.run("data_tests", (SQL / "tests" / "data_tests.sql").read_text(encoding="utf-8"))]
    df = pd.DataFrame(rows)
    df["status"] = df.apply(lambda r: "PASS" if r.failures == 0 else ("FAIL" if r.severity == "error" else "WARN"), axis=1)
    RESULTS.mkdir(exist_ok=True)
    df.to_csv(RESULTS / "data_quality.csv", index=False)
    print(df[["status", "test", "failures", "detail"]].to_string(index=False))
    return df


def download(wh: Warehouse) -> None:
    MARTS.mkdir(parents=True, exist_ok=True)
    for t in wh.cfg["marts"]:
        df = wh.download(t)
        for c in df.columns:  # BigQuery DATE comes back as db-dtypes 'dbdate'; store plain datetimes
            if str(df[c].dtype) == "dbdate":
                df[c] = pd.to_datetime(df[c].astype(str))
        df.to_parquet(MARTS / f"{t}.parquet", index=False)
        print(f"download {t:18s} {len(df):>9,} rows")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-build", action="store_true", help="only re-run tests and downloads")
    args = ap.parse_args(argv)
    wh = Warehouse()
    if not args.skip_build:
        build(wh)
    dq = test(wh)
    if (dq.status == "FAIL").any():
        print("data tests failed - marts not downloaded", file=sys.stderr)
        return 1
    download(wh)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
