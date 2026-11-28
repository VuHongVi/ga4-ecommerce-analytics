"""BigQuery access with a mandatory cost guard.

Every statement goes through `Warehouse.run()`:
1. render `{{source_table}}` / `{{dataset}}` placeholders from config/config.yaml;
2. dry-run: the estimated bytes are logged and the statement is BLOCKED if it exceeds
   `max_bytes_per_query` or would push this month's total above `monthly_budget_bytes`;
3. real run with `maximum_bytes_billed` as a server-side cap;
4. bytes processed / billed are appended to results/query_cost_log.csv.

Authentication: Application Default Credentials when present; otherwise the short-lived token of
the active `gcloud` account (`gcloud auth print-access-token`), so no key file is ever stored.
"""
from __future__ import annotations

import csv
import hashlib
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "config.yaml"
COST_LOG = ROOT / "results" / "query_cost_log.csv"


class QueryBlockedError(RuntimeError):
    """The dry-run estimate violates the cost guard."""


def load_config(path: Path = CONFIG) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def render(sql: str, cfg: dict) -> str:
    bq = cfg["bigquery"]
    values = {"source_table": bq["source_table"], "dataset": f'{bq["project_id"]}.{bq["dataset"]}'}

    def sub(m: re.Match) -> str:
        key = m.group(1).strip()
        if key not in values:
            raise KeyError(f"unknown placeholder {{{{{key}}}}}")
        return values[key]

    return re.sub(r"\{\{\s*(\w+)\s*\}\}", sub, sql)


def _credentials():
    import google.auth
    from google.oauth2.credentials import Credentials
    try:
        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/bigquery"])
        return creds
    except Exception:  # no ADC on this machine: borrow the gcloud user token (valid ~1 h)
        gcloud = shutil.which("gcloud") or shutil.which("gcloud.cmd")
        if not gcloud:
            raise RuntimeError("No credentials: run `gcloud auth application-default login`.")
        token = subprocess.run([gcloud, "auth", "print-access-token"], capture_output=True, text=True,
                               check=True).stdout.strip()
        return Credentials(token=token)


class Warehouse:
    def __init__(self, cfg: dict | None = None):
        from google.cloud import bigquery
        self.cfg = cfg or load_config()
        self.bigquery = bigquery
        bq = self.cfg["bigquery"]
        self.client = bigquery.Client(project=bq["project_id"], credentials=_credentials(), location=bq["location"])
        self.guard = self.cfg["cost_guard"]

    # ----------------------------------------------------------------- cost guard
    def _month_bytes(self) -> int:
        if not COST_LOG.exists():
            return 0
        month = datetime.now(timezone.utc).strftime("%Y-%m")
        with COST_LOG.open(encoding="utf-8") as f:
            return sum(int(r["bytes_billed"] or 0) for r in csv.DictReader(f) if r["timestamp_utc"].startswith(month))

    def _log(self, name: str, sql: str, action: str, processed: int, billed: int, job_id: str = "") -> None:
        COST_LOG.parent.mkdir(parents=True, exist_ok=True)
        new = not COST_LOG.exists()
        with COST_LOG.open("a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["timestamp_utc", "name", "sql_hash", "action", "bytes_processed", "bytes_billed",
                            "ref_cost_usd", "job_id"])
            ref = billed / 1e12 * self.guard["usd_per_tb_reference"]
            w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), name,
                        hashlib.sha1(sql.encode()).hexdigest()[:12], action, processed, billed, f"{ref:.4f}", job_id])

    def run(self, name: str, sql_template: str):
        sql = render(sql_template, self.cfg)
        dry = self.client.query(sql, job_config=self.bigquery.QueryJobConfig(dry_run=True, use_query_cache=False))
        est = int(dry.total_bytes_processed or 0)
        if est > self.guard["max_bytes_per_query"]:
            self._log(name, sql, "blocked_per_query", est, 0)
            raise QueryBlockedError(f"{name}: {est:,} bytes > per-query limit")
        if self._month_bytes() + est > self.guard["monthly_budget_bytes"]:
            self._log(name, sql, "blocked_monthly", est, 0)
            raise QueryBlockedError(f"{name}: monthly budget would be exceeded")
        job = self.client.query(sql, job_config=self.bigquery.QueryJobConfig(
            maximum_bytes_billed=max(est * 2, 10 * 1024**2)))
        result = job.result()
        self._log(name, sql, "run", int(job.total_bytes_processed or 0), int(job.total_bytes_billed or 0), job.job_id)
        return result

    def download(self, table: str):
        bq = self.cfg["bigquery"]
        return self.client.list_rows(f'{bq["project_id"]}.{bq["dataset"]}.{table}').to_dataframe(
            create_bqstorage_client=False)
