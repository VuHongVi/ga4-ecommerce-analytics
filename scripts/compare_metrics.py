"""Compare two metrics.json files (committed vs freshly regenerated) and fail on real drift.

    python scripts/compare_metrics.py committed.json results/metrics.json

Counts and exact values must match; model and optimiser outputs may move slightly across platforms,
so floats pass within 1% relative or 1e-4 absolute.
"""
from __future__ import annotations

import json
import math
import sys

REL, ABS = 0.01, 1e-4


def walk(a, b, path="") -> list[str]:
    if isinstance(a, dict) and isinstance(b, dict):
        out = [f"{path}/{k}: missing" for k in a.keys() - b.keys()]
        return out + [e for k in a.keys() & b.keys() for e in walk(a[k], b[k], f"{path}/{k}")]
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{path}: length {len(a)} != {len(b)}"]
        return [e for i, (x, y) in enumerate(zip(a, b)) for e in walk(x, y, f"{path}[{i}]")]
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return [] if math.isclose(a, b, rel_tol=REL, abs_tol=ABS) else [f"{path}: {a} != {b}"]
    return [] if a == b else [f"{path}: {a!r} != {b!r}"]


def main(old: str, new: str) -> int:
    diffs = walk(json.load(open(old, encoding="utf-8")), json.load(open(new, encoding="utf-8")))
    for d in diffs:
        print(d)
    print(f"{len(diffs)} difference(s)")
    return 1 if diffs else 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:3]))
