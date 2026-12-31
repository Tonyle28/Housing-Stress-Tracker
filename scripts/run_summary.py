"""Markdown summary of a pipeline run: rows per landing file, VHR snapshots, dbt results.

Run from the repo root; GitHub Actions appends the output to the run's summary page.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print("## Pipeline run\n")
    print("| Landing file | Rows |\n|---|---:|")
    for path in sorted(p for p in (ROOT / "data" / "landing").glob("*.parquet") if not p.name.startswith("._")):
        try:
            rows = f"{len(pd.read_parquet(path)):,}"
        except Exception as exc:  # a broken file should show up here, not stop the summary
            rows = f"unreadable ({type(exc).__name__})"
        print(f"| `{path.stem}` | {rows} |")

    snapshots = sorted((ROOT / "data" / "raw" / "s12_vhr").glob("*.html"))
    print(f"\nVHR snapshots kept: **{len(snapshots)}**" + (f" (latest `{snapshots[-1].name}`)" if snapshots else ""))

    results = ROOT / "dbt" / "target" / "run_results.json"
    if results.exists():
        data = json.loads(results.read_text())
        counts = Counter(r["status"] for r in data["results"])
        print("\ndbt build: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
        bad = [r for r in data["results"] if r["status"] in ("error", "fail", "warn")]
        for r in bad:
            print(f"- **{r['status']}** `{r['unique_id']}`: {(r.get('message') or '').splitlines()[0][:200]}")
    else:
        print("\ndbt build: no results (did not run)")


if __name__ == "__main__":
    main()
