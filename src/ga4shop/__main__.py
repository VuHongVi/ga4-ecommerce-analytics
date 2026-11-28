"""python -m ga4shop : run every analysis level on the downloaded marts.

Writes results/metrics.json (every number quoted in the README and the Power BI report),
results/tables/*.csv (the Power BI model's tables) and models/propensity_model.joblib.
The BigQuery build is a separate step: python -m ga4shop.pipeline
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

from . import analysis, prescriptive
from .data import RESULTS
from .models import attribution, forecast, propensity, segments

TABLES = RESULTS / "tables"


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if np.isnan(o) else round(float(o), 6)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o.date())
    return o


def main() -> None:
    metrics, tables = {}, {}
    steps = [("descriptive", analysis.descriptive), ("diagnostic", analysis.diagnostic),
             ("propensity", propensity.run), ("forecast", forecast.run),
             ("attribution", attribution.run), ("segments", segments.run)]
    for name, fn in steps:
        t0 = time.time()
        m, t = fn()
        metrics[name], tables = m, {**tables, **t}
        print(f"{name:12s} {time.time() - t0:6.1f}s  tables: {', '.join(t)}")
    m, t = prescriptive.run(metrics, tables)
    metrics["prescriptive"], tables = m, {**tables, **t}
    dq = pd.read_csv(RESULTS / "data_quality.csv")
    metrics["data_quality"] = {"tests": int(len(dq)), "pass": int((dq.status == "PASS").sum()),
                               "warn": int((dq.status == "WARN").sum()), "fail": int((dq.status == "FAIL").sum())}
    TABLES.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_csv(TABLES / f"{name}.csv", index=False, float_format="%.10g")
    (RESULTS / "metrics.json").write_text(json.dumps(_clean(metrics), indent=2) + "\n", encoding="utf-8")
    print(f"metrics.json + {len(tables)} tables written")


if __name__ == "__main__":
    main()
