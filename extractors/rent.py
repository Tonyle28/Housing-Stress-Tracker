"""S01 extractor: Homes Victoria "Quarterly median rents by LGA".

Layout notes: docs/sources/S01_median_rents_layout.md

    fetch()  -> download the latest XLSX to data/raw/ and update the manifest
    parse()  -> wide Excel workbook -> tidy DataFrame
    run()    -> fetch + parse + write Parquet to data/landing/

Run:  python -m extractors.rent
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

CKAN_URL = "https://discover.data.vic.gov.au/api/3/action/package_show"
DATASET_ID = "rental-report-quarterly-quarterly-median-rents-by-lga"
USER_AGENT = "housing-stress-tracker/0.1 (personal portfolio project)"

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw" / "s01_median_rents"
LANDING_DIR = ROOT / "data" / "landing"
MANIFEST = RAW_DIR / "manifest.json"
OUTPUT = LANDING_DIR / "s01_median_rent_lga.parquet"

MONTH_END = {"mar": (3, 31), "jun": (6, 30), "sep": (9, 30), "dec": (12, 31)}
# Rows in column B that are subtotals, not LGAs.
NON_LGA = {"Group Total", "Table Total", "Metro", "Non-Metro", "Victoria"}
SUPPRESSED = "-"


# --------------------------------------------------------------------------- fetch
def _quarter_key(text: str) -> tuple[int, int] | None:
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
        key = _quarter_key(res.get("name") or "") or _quarter_key(res.get("url") or "")
        if key and (best is None or key > best[0]):
            best = (key, res)
    if best is None:
        raise RuntimeError("No XLSX resource with a recognisable quarter in the CKAN package")
    return best[1]


def fetch(force: bool = False) -> tuple[Path, bool]:
    """Download the newest file. Returns (path, changed_since_last_run)."""
    headers = {"User-Agent": USER_AGENT}
    pkg = requests.get(CKAN_URL, params={"id": DATASET_ID}, headers=headers, timeout=60)
    pkg.raise_for_status()
    package = pkg.json()["result"]
    res = latest_resource(package)

    resp = requests.get(res["url"], headers=headers, timeout=120)
    resp.raise_for_status()
    content = resp.content
    if content[:2] != b"PK":  # xlsx is a zip; guards against HTML error/outage pages
        raise RuntimeError(f"{res['url']} did not return an XLSX file")

    sha = hashlib.sha256(content).hexdigest()
    previous = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    changed = force or previous.get("sha256") != sha

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    path = RAW_DIR / f"median_rents_lga_{sha[:8]}_{stamp}.xlsx"
    if changed or not path.exists():
        path.write_bytes(content)
        MANIFEST.write_text(
            json.dumps(
                {
                    "dataset": DATASET_ID,
                    "resource_name": res.get("name"),
                    "source_url": res["url"],
                    "sha256": sha,
                    "bytes": len(content),
                    "downloaded_at": datetime.now(timezone.utc).isoformat(),
                    "file": path.name,
                    "metadata_modified": package.get("metadata_modified"),
                },
                indent=2,
            )
        )
    else:
        path = RAW_DIR / previous["file"]
    return path, changed


# --------------------------------------------------------------------------- parse
def _quarter_end(label: str) -> pd.Timestamp:
    m = re.fullmatch(r"\s*([A-Za-z]{3})[a-z]*\s+(\d{4})\s*", str(label))
    if not m or m.group(1).lower() not in MONTH_END:
        raise ValueError(f"Unrecognised quarter label: {label!r}")
    month, day = MONTH_END[m.group(1).lower()]
    return pd.Timestamp(year=int(m.group(2)), month=month, day=day)


def _parse_sheet(raw: pd.DataFrame, dwelling_type: str) -> pd.DataFrame:
    """raw = sheet read with header=None. Rows: 0 title, 1 quarter, 2 Count/Median, 3+ data."""
    periods = raw.iloc[1, 2:].ffill()
    metrics = raw.iloc[2, 2:]
    body = raw.iloc[3:].copy()
    body[0] = body[0].ffill()  # region only appears on the first row of each region
    body = body[body[1].notna() & ~body[1].isin(NON_LGA)]
    # The METRO NON-METRO block sits after a blank row and uses non-LGA labels (excluded above).

    frames = []
    for col in raw.columns[2:]:
        if pd.isna(metrics[col]) or pd.isna(periods[col]):
            continue
        frames.append(
            pd.DataFrame(
                {
                    "region": body[0].to_numpy(),
                    "lga": body[1].to_numpy(),
                    "quarter": _quarter_end(periods[col]),
                    "metric": str(metrics[col]).strip().lower(),
                    "value": body[col].to_numpy(),
                }
            )
        )
    long = pd.concat(frames, ignore_index=True)
    wide = long.pivot_table(
        index=["region", "lga", "quarter"], columns="metric", values="value", aggfunc="first"
    ).reset_index()

    out = pd.DataFrame(
        {
            "region": wide["region"],
            "lga": wide["lga"],
            "dwelling_type": dwelling_type,
            "quarter": wide["quarter"],
            "lettings_count": pd.to_numeric(wide["count"], errors="coerce").astype("Int64"),
            "median_rent_weekly": pd.to_numeric(wide["median"], errors="coerce").astype("Int64"),
        }
    )
    out["is_suppressed"] = (wide["count"] == SUPPRESSED) | (wide["median"] == SUPPRESSED)
    return out


def parse(path: Path) -> pd.DataFrame:
    """Wide workbook -> tidy table. Grain: LGA x dwelling type x quarter."""
    sheets = pd.read_excel(path, sheet_name=None, header=None)
    parts = [_parse_sheet(df, name.strip()) for name, df in sheets.items()]
    out = pd.concat(parts, ignore_index=True)
    return out.sort_values(["dwelling_type", "lga", "quarter"]).reset_index(drop=True)


# --------------------------------------------------------------------------- run
def run(force: bool = False) -> pd.DataFrame:
    path, changed = fetch(force=force)
    if not changed and OUTPUT.exists():
        print(f"No new release (file unchanged: {path.name}); keeping {OUTPUT.name}")
        return pd.read_parquet(OUTPUT)
    df = parse(path)
    LANDING_DIR.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUTPUT, index=False)  # full reload: sources revise history
    print(f"Wrote {len(df):,} rows to {OUTPUT.relative_to(ROOT)}")
    return df


if __name__ == "__main__":
    run()
