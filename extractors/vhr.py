"""S12 extractor: Victorian Housing Register (VHR) applications, state level, quarterly.

Layout notes: docs/sources/S12_vhr_layout.md

    fetch()       -> download the VHR web page (HTML)
    parse_html()  -> 20 HTML tables -> tidy DataFrame, with checks
    run()         -> fetch + keep a snapshot if the numbers changed + rebuild Parquet from ALL snapshots

Run:  python -m extractors.vhr

Unlike S01/S04, the page only shows the last 5 quarters. History exists only if we keep every
snapshot, so raw HTML is kept whenever the parsed numbers change (not when only the markup changes),
and data/landing/s12_vhr.parquet is rebuilt from all snapshots on every run (full reload, history kept).
Revised figures appear as a new snapshot; staging picks the latest snapshot per quarter.
"""

from __future__ import annotations

import hashlib
import re
import warnings
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

from extractors import common

URL = common.source_config("S12")["url"]
RAW_DIR = common.RAW_ROOT / "s12_vhr"
OUTPUT = common.LANDING_DIR / "s12_vhr.parquet"

# Heading topic (before the dash) -> table_id
TOPICS: list[tuple[str, str]] = [
    (r"applications by type", "application_type"),
    (r"vhr category", "vhr_category"),
    (r"applications approved for the reason of family violence", "family_violence"),
    (r"households where one or more (individuals|people) identify as aboriginal", "aboriginal"),
    (r"household type", "household_type"),
    (r"number of bedrooms", "bedrooms"),
    (r"preferred social housing provider", "preferred_provider"),
]
# Heading scope (after the dash) -> (applicant_group, application_subset)
SCOPES: dict[str, tuple[str, str]] = {
    "new applications only": ("new", "all"),
    "new priority access applications": ("new", "priority_access"),
    "new register of interest applications": ("new", "register_of_interest"),
    "transfer applications only": ("transfer", "all"),
}
ALL_TOPICS = [table_id for _, table_id in TOPICS]
SPLIT_TOPICS = ["aboriginal", "household_type", "bedrooms"]  # also shown per application type
EXPECTED_TABLES = (
    {("new", "all", t) for t in ALL_TOPICS}
    | {("new", s, t) for s in ("priority_access", "register_of_interest") for t in SPLIT_TOPICS}
    | {("transfer", "all", t) for t in ALL_TOPICS}
)  # 20 tables
CATEGORY_FIXES = {"Singles general": "Single general"}  # label differs in one table only
KEYS = ["applicant_group", "application_subset", "table_id", "category", "quarter"]
COLUMNS = [*KEYS, "is_total", "value", "is_suppressed", "row_order"]

_DASH = re.compile(r"\s+[\u2014\u2013-]\s+")  # em dash, en dash or hyphen with spaces
_NUMBER = re.compile(r"\d{1,3}(,\d{3})*")
_DOT_THOUSANDS = re.compile(r"\d{1,3}\.\d{3}")  # source typo, e.g. '3.558' for 3,558
_QUARTER_MONTHS = {3, 6, 9, 12}
TOTAL_TOLERANCE = 0.01  # the source itself has small arithmetic slips (e.g. 27 in transfer bedrooms Jun-26)


# --------------------------------------------------------------------------- fetch
def fetch() -> bytes:
    content = common.http_get(URL)
    if b"Victorian Housing Register" not in content or b"<table" not in content:
        raise RuntimeError(f"{URL} did not return the VHR data page")
    return content


# --------------------------------------------------------------------------- parse
def _text(node) -> str:
    return " ".join(node.get_text(" ").replace("\xa0", " ").split())


def _classify(heading: str) -> tuple[str, str, str]:
    parts = _DASH.split(heading)
    if len(parts) != 2:
        raise ValueError(f"Unexpected VHR table heading: {heading!r}")
    topic, scope = (p.strip().lower() for p in parts)
    table_id = next((tid for pattern, tid in TOPICS if re.fullmatch(pattern, topic)), None)
    if table_id is None or scope not in SCOPES:
        raise ValueError(f"Unknown VHR table heading: {heading!r}")
    return (*SCOPES[scope], table_id)


def _quarter_end(label: str) -> pd.Timestamp:
    """'Sep-26' -> 2026-09-30."""
    month = datetime.strptime(label, "%b-%y")
    if month.month not in _QUARTER_MONTHS:
        raise ValueError(f"Not a quarter-end month: {label!r}")
    return pd.Timestamp(month) + pd.offsets.MonthEnd(0)


def _value(cell: str) -> tuple[int | None, bool]:
    if cell == "<5":
        return None, True
    if _NUMBER.fullmatch(cell):
        return int(cell.replace(",", "")), False
    if _DOT_THOUSANDS.fullmatch(cell):
        return int(cell.replace(".", "")), False
    raise ValueError(f"Unexpected VHR cell value: {cell!r}")


def _parse_table(table, key: tuple[str, str, str]) -> list[dict]:
    rows = [[_text(td) for td in tr.find_all(["td", "th"])] for tr in table.find_all("tr")]
    header, body = rows[0], rows[1:]
    if header[0] != "" or len(header) < 2:
        raise ValueError(f"{key}: unexpected header row {header}")
    quarters = [_quarter_end(label) for label in header[1:]]
    records = []
    for order, row in enumerate(body):
        if len(row) != len(header):
            raise ValueError(f"{key}: row {row[0]!r} has {len(row)} cells, expected {len(header)}")
        category = CATEGORY_FIXES.get(row[0], row[0])
        for quarter, cell in zip(quarters, row[1:]):
            value, suppressed = _value(cell)
            records.append(
                dict(zip(["applicant_group", "application_subset", "table_id"], key))
                | {"category": category, "quarter": quarter, "is_total": category == "Total",
                   "value": value, "is_suppressed": suppressed, "row_order": order}
            )
    return records


def _check_totals(df: pd.DataFrame) -> None:
    """Rows must add up to Total; each '<5' can hide 0-4.

    A gap of up to 1% of the total is a slip in the source: warn and keep the published figures.
    A larger gap means the page or the parser is wrong (e.g. a misread '3.558'): stop.
    """
    keys = ["applicant_group", "application_subset", "table_id", "quarter"]
    parts = df[~df["is_total"]].groupby(keys).agg(
        parts=("value", "sum"), hidden=("is_suppressed", "sum")
    )
    totals = df[df["is_total"]].set_index(keys)["value"]
    joined = parts.join(totals.rename("total"), how="outer")
    if joined["total"].isna().any():
        raise ValueError(f"Tables without a Total row: {joined[joined['total'].isna()].index.tolist()}")
    gap = joined["total"] - joined["parts"]
    off = joined[(gap < 0) | (gap > 4 * joined["hidden"])]
    gross = off[(gap.loc[off.index].abs() > TOTAL_TOLERANCE * off["total"])]
    if not gross.empty:
        raise ValueError(f"Rows do not add up to Total:\n{gross}")
    if not off.empty:
        warnings.warn(f"Source rows differ slightly from their Total (kept as published):\n{off}", stacklevel=3)

    # Every table of the same group/subset describes the same applicants (family violence is a subset).
    t = df[df["is_total"] & (df["table_id"] != "family_violence")]
    spread = t.groupby(["applicant_group", "application_subset", "quarter"])["value"].nunique()
    if (spread > 1).any():
        raise ValueError(f"Totals differ between tables: {spread[spread > 1].index.tolist()}")
    by_type = df[(df["table_id"] == "application_type") & (df["applicant_group"] == "new")]
    for subset, label in [("priority_access", "Priority"), ("register_of_interest", "Register of interest")]:
        expected = by_type[by_type["category"] == label].set_index("quarter")["value"]
        got = t[t["application_subset"] == subset].groupby("quarter")["value"].first()
        if not got.eq(expected.reindex(got.index)).all():
            raise ValueError(f"{subset} tables do not match the '{label}' row of applications by type")


def parse_html(content: bytes | str) -> pd.DataFrame:
    """VHR page -> tidy table. Grain: applicant_group x application_subset x table_id x category x quarter."""
    soup = BeautifulSoup(content, "html.parser")
    records, seen = [], set()
    for table in soup.find_all("table"):
        heading = table.find_previous("h3")
        if heading is None:
            raise ValueError("VHR table without a heading")
        key = _classify(_text(heading))
        if key in seen:
            raise ValueError(f"Duplicate VHR table: {key}")
        seen.add(key)
        records += _parse_table(table, key)

    if missing := EXPECTED_TABLES - seen:
        raise ValueError(f"VHR page is missing tables: {sorted(missing)}")
    df = pd.DataFrame(records, columns=COLUMNS)
    df["value"] = df["value"].astype("Int64")
    if df.duplicated(KEYS).any():
        raise ValueError(f"Duplicate rows: {df[df.duplicated(KEYS, keep=False)][KEYS].values.tolist()}")
    if df.groupby(["applicant_group", "application_subset", "table_id"])["quarter"].nunique().nunique() != 1:
        raise ValueError("VHR tables cover different quarters")
    _check_totals(df)
    return df.sort_values([*KEYS[:3], "row_order", "quarter"]).reset_index(drop=True)


def parse(path: Path) -> pd.DataFrame:
    return parse_html(path.read_bytes())


# --------------------------------------------------------------------------- snapshots
def data_hash(df: pd.DataFrame) -> str:
    """Hash of the numbers only, so markup changes on the page do not create a new snapshot."""
    canonical = df.sort_values(KEYS)[COLUMNS].to_csv(index=False).encode()
    return hashlib.sha256(canonical).hexdigest()


def save_snapshot(raw_dir: Path, content: bytes, df: pd.DataFrame) -> bool:
    """Keep the page if its numbers differ from the latest snapshot. Returns True if kept."""
    manifest = common.read_manifest(raw_dir)
    snapshots = manifest.get("snapshots", [])
    sha = data_hash(df)
    if snapshots and snapshots[-1]["data_sha256"] == sha and (raw_dir / snapshots[-1]["file"]).exists():
        return False
    raw_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    path = raw_dir / f"vhr_{sha[:8]}_{now:%Y%m%dT%H%M%S}.html"
    path.write_bytes(content)
    snapshots.append({
        "file": path.name,
        "sha256": hashlib.sha256(content).hexdigest(),
        "data_sha256": sha,
        "bytes": len(content),
        "downloaded_at": now.isoformat(),
    })
    common._write_manifest(raw_dir, {"source_url": URL, "snapshots": snapshots})
    return True


def build_landing(raw_dir: Path) -> pd.DataFrame:
    """All snapshots stacked, one snapshot_at per page download."""
    frames = []
    for snap in common.read_manifest(raw_dir).get("snapshots", []):
        df = parse(raw_dir / snap["file"])
        df.insert(0, "snapshot_at", pd.Timestamp(snap["downloaded_at"]))
        frames.append(df)
    if not frames:
        raise RuntimeError(f"No VHR snapshots in {raw_dir}")
    return pd.concat(frames, ignore_index=True)


# --------------------------------------------------------------------------- run
def run(force: bool = False, raw_dir: Path = RAW_DIR, output: Path = OUTPUT) -> pd.DataFrame:
    content = fetch()
    df = parse_html(content)  # fails before anything is saved if the page changed shape
    kept = save_snapshot(raw_dir, content, df)
    if not kept and not force and output.exists():
        print("VHR numbers unchanged since the last snapshot; keeping", output.name)
        return pd.read_parquet(output)

    landing = build_landing(raw_dir)
    output.parent.mkdir(parents=True, exist_ok=True)
    landing.to_parquet(output, index=False)
    n = landing["snapshot_at"].nunique()
    print(f"Wrote {len(landing):,} rows from {n} snapshot(s) to {output.name}")
    return landing


if __name__ == "__main__":
    run()
