"""Shared plumbing for all extractors: connections, raw-file storage, change detection, Parquet.

Each source module keeps only what is specific to it: finding its file, checking it, and parse().
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
RAW_ROOT = ROOT / "data" / "raw"
LANDING_DIR = ROOT / "data" / "landing"
SOURCES_FILE = Path(__file__).with_name("sources.yml")

USER_AGENT = "housing-stress-tracker/0.1 (personal portfolio project)"
CKAN_PACKAGE_SHOW = "https://discover.data.vic.gov.au/api/3/action/package_show"
ABS_DATA_URL = "https://data.api.abs.gov.au/rest/data"
ABS_CSV_ACCEPT = "application/vnd.sdmx.data+csv;version=1.0.0"


# --------------------------------------------------------------------------- registry
def load_sources() -> list[dict]:
    return yaml.safe_load(SOURCES_FILE.read_text())["sources"]


def source_config(source_id: str) -> dict:
    for source in load_sources():
        if source["id"] == source_id:
            return source
    raise KeyError(f"{source_id} is not in {SOURCES_FILE.name}")


# --------------------------------------------------------------------------- connections
def http_get(url: str, *, params: dict | None = None, accept: str | None = None, timeout: int = 60) -> bytes:
    headers = {"User-Agent": USER_AGENT}
    if accept:
        headers["Accept"] = accept
    resp = requests.get(url, params=params, headers=headers, timeout=timeout)
    resp.raise_for_status()
    return resp.content


def ckan_package(dataset_id: str) -> dict:
    """DataVic dataset metadata, including the list of downloadable resources."""
    return json.loads(http_get(CKAN_PACKAGE_SHOW, params={"id": dataset_id}))["result"]


def abs_url(dataflow: str, key: str) -> str:
    return f"{ABS_DATA_URL}/{dataflow}/{key}"


ABS_QUARTER_END = {1: (3, 31), 2: (6, 30), 3: (9, 30), 4: (12, 31)}


def abs_quarter_end(period: str) -> pd.Timestamp:
    """ABS TIME_PERIOD '2025-Q3' -> 2025-09-30 (same quarter-end convention as rent)."""
    year, q = period.split("-Q")
    month, day = ABS_QUARTER_END[int(q)]
    return pd.Timestamp(year=int(year), month=month, day=day)


def abs_csv(dataflow: str, key: str, labels: bool = False) -> bytes:
    """One ABS Data API query as SDMX CSV. labels=True writes each code as 'code: label'."""
    accept = ABS_CSV_ACCEPT + (";labels=both" if labels else "")
    content = http_get(abs_url(dataflow, key), accept=accept)
    if not content.startswith(b"DATAFLOW,"):  # guards against HTML error / outage pages
        raise RuntimeError(f"{abs_url(dataflow, key)} did not return SDMX CSV")
    return content


# --------------------------------------------------------------------------- raw files + manifest
def read_manifest(raw_dir: Path) -> dict:
    path = raw_dir / "manifest.json"
    return json.loads(path.read_text()) if path.exists() else {}


def _write_manifest(raw_dir: Path, manifest: dict) -> None:
    (raw_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))


def save_raw(raw_dir: Path, content: bytes, stem: str, suffix: str, meta: dict) -> tuple[Path, bool]:
    """Keep the downloaded file only if its content is new. Returns (path, changed)."""
    sha = hashlib.sha256(content).hexdigest()
    previous = read_manifest(raw_dir)
    if previous.get("sha256") == sha and (raw_dir / previous["file"]).exists():
        return raw_dir / previous["file"], False

    raw_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    path = raw_dir / f"{stem}_{sha[:8]}_{now:%Y%m%d}{suffix}"
    path.write_bytes(content)
    _write_manifest(
        raw_dir,
        {**meta, "sha256": sha, "bytes": len(content), "downloaded_at": now.isoformat(), "file": path.name},
    )
    return path, True


# --------------------------------------------------------------------------- run
def run_source(
    fetch: Callable[[], tuple[Path, bool]],
    parse: Callable[[Path], pd.DataFrame],
    raw_dir: Path,
    output: Path,
    force: bool = False,
) -> pd.DataFrame:
    """fetch -> parse -> Parquet. Skips only if this exact file was already parsed successfully."""
    path, _ = fetch()
    manifest = read_manifest(raw_dir)
    if not force and output.exists() and manifest.get("parsed_sha256") == manifest.get("sha256"):
        print(f"No new release (file unchanged: {path.name}); keeping {output.name}")
        return pd.read_parquet(output)

    df = parse(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output, index=False)  # full reload: sources revise history
    _write_manifest(raw_dir, {**manifest, "parsed_sha256": manifest.get("sha256")})
    print(f"Wrote {len(df):,} rows to {output.name}")
    return df
