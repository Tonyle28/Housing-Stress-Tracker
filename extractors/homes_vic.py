"""Shared code for Homes Victoria Rental Report workbooks (S01, S02, S03).

All three come from DataVic (CKAN) as one XLSX per quarter; each file is cumulative (full history),
so only the newest one is needed. Every sheet has the same wide layout:

    row 1   title
    row 2   label header in the first column(s); then the quarter label ("Jun 2026") repeated
            over the metric columns of that quarter
    row 3   metric names ("Count"/"Median", or "Affordable"/"Percent")
    row 4+  data: label column(s), then values. '-' = suppressed. Subtotal rows are mixed in.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from extractors import common

MONTH_END = {"mar": (3, 31), "jun": (6, 30), "sep": (9, 30), "dec": (12, 31)}
SUPPRESSED = "-"


# --------------------------------------------------------------------------- fetch
def quarter_key(text: str) -> tuple[int, int] | None:
    """Return (year, month) for text like 'Median Rents by LGA Sept 2024' or a URL slug."""
    t = text.lower().replace("-", " ")
    m = re.search(r"\b(mar|jun|sep|dec)[a-z]*\W+(?:quarter\W+)?(\d{4})", t)
    if not m:
        return None
    return int(m.group(2)), MONTH_END[m.group(1)][0]


def latest_resource(package: dict) -> dict:
    """Pick the XLSX resource for the newest quarter."""
    best: tuple[tuple[int, int], dict] | None = None
    for res in package["resources"]:
        if (res.get("format") or "").upper() != "XLSX":
            continue
        key = quarter_key(res.get("name") or "") or quarter_key(res.get("url") or "")
        if key and (best is None or key > best[0]):
            best = (key, res)
    if best is None:
        raise RuntimeError("No XLSX resource with a recognisable quarter in the CKAN package")
    return best[1]


def fetch_latest(dataset_id: str, raw_dir: Path, stem: str) -> tuple[Path, bool]:
    """Download the newest XLSX of a DataVic dataset. Returns (path, changed_since_last_download)."""
    package = common.ckan_package(dataset_id)
    res = latest_resource(package)
    content = common.http_get(res["url"], timeout=120)
    if content[:2] != b"PK":  # xlsx is a zip; guards against HTML error/outage pages
        raise RuntimeError(f"{res['url']} did not return an XLSX file")
    meta = {
        "dataset": dataset_id,
        "resource_name": res.get("name"),
        "source_url": res["url"],
        "metadata_modified": package.get("metadata_modified"),
    }
    return common.save_raw(raw_dir, content, stem, ".xlsx", meta)


# --------------------------------------------------------------------------- parse
def quarter_end(label: str) -> pd.Timestamp:
    """'Jun 1999' / 'Sept 2024' -> quarter-end date."""
    m = re.fullmatch(r"\s*([A-Za-z]{3})[a-z]*\s*(\d{4})\s*", str(label))  # S03 has "Dec2013"
    if not m or m.group(1).lower() not in MONTH_END:
        raise ValueError(f"Unrecognised quarter label: {label!r}")
    month, day = MONTH_END[m.group(1).lower()]
    return pd.Timestamp(year=int(m.group(2)), month=month, day=day)


def wide_to_long(
    raw: pd.DataFrame,
    labels: dict[int, str],
    key_col: int,
    drop: set[str],
    ffill: tuple[int, ...] = (),
) -> pd.DataFrame:
    """One sheet (read with header=None) -> long rows: <labels>, quarter, metric, value.

    labels: column index -> output name, e.g. {0: "region", 1: "lga"}
    key_col: the label column whose blank or subtotal rows (in `drop`) are removed
    ffill:   label columns filled downwards (a region is written only on its first row)
    Values are returned as read; callers convert and flag '-' as suppressed.
    """
    first = max(labels) + 1
    periods = raw.iloc[1, first:].ffill()
    metrics = raw.iloc[2, first:]
    body = raw.iloc[3:].copy()
    for c in ffill:
        body[c] = body[c].ffill()
    key = body[key_col]
    body = body[key.notna() & ~key.astype(str).str.strip().isin(drop)]

    frames = []
    for col in raw.columns[first:]:
        if pd.isna(metrics[col]) or pd.isna(periods[col]):
            continue  # stray cells outside the table
        frame = {name: body[c].to_numpy() for c, name in labels.items()}
        frame |= {"quarter": quarter_end(periods[col]),
                  "metric": str(metrics[col]).strip().lower(),
                  "value": body[col].to_numpy()}
        frames.append(pd.DataFrame(frame))
    if not frames:
        raise ValueError("No quarter columns found in sheet")
    return pd.concat(frames, ignore_index=True)


def pivot_metrics(long: pd.DataFrame, index: list[str]) -> pd.DataFrame:
    """Long rows -> one row per <index> with one column per metric (values as read)."""
    return long.pivot_table(index=index, columns="metric", values="value", aggfunc="first").reset_index()
