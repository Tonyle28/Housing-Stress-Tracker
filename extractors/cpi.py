"""S04 extractor: ABS Consumer Price Index, Melbourne, All groups (quarterly).

Layout notes: docs/sources/S04_cpi_layout.md

    fetch()  -> download the quarterly series (CSV) to data/raw/ and update the manifest
    parse()  -> SDMX CSV -> tidy DataFrame (quarter end date, index value)
    run()    -> fetch + parse + write Parquet to data/landing/

Run:  python -m extractors.cpi

Decision D6: dataflow ABS,CPI,2.0.0, base Sep 2025 = 100. ABS rebases the whole history at once,
so never mix files from before and after a rebase. The full series is always reloaded.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from extractors import common

# key = index 10001 (All groups CPI), Original, region 2 (Melbourne), Quarterly
DATAFLOW = common.source_config("S04")["dataflow"]
SERIES_KEY = common.source_config("S04")["key"]
EXPECTED_DATAFLOW = "ABS:CPI(2.0.0)"
RAW_DIR = common.RAW_ROOT / "s04_cpi_melbourne"
OUTPUT = common.LANDING_DIR / "s04_cpi_melbourne.parquet"

REQUIRED_COLUMNS = {"DATAFLOW", "FREQ", "TIME_PERIOD", "OBS_VALUE", "BASE_PERIOD"}
QUARTER_END = {1: (3, 31), 2: (6, 30), 3: (9, 30), 4: (12, 31)}


# --------------------------------------------------------------------------- fetch
def fetch() -> tuple[Path, bool]:
    """Download the full quarterly series. Returns (path, changed_since_last_download)."""
    content = common.abs_csv(DATAFLOW, SERIES_KEY)
    meta = {
        "dataflow": DATAFLOW,
        "series_key": SERIES_KEY,
        "source_url": common.abs_url(DATAFLOW, SERIES_KEY),
    }
    return common.save_raw(RAW_DIR, content, "cpi_melbourne_q", ".csv", meta)


# --------------------------------------------------------------------------- parse
def _quarter_end(period: str) -> pd.Timestamp:
    """'2025-Q3' -> 2025-09-30."""
    year, q = period.split("-Q")
    month, day = QUARTER_END[int(q)]
    return pd.Timestamp(year=int(year), month=month, day=day)


def parse(path: Path) -> pd.DataFrame:
    """SDMX CSV -> tidy table. Grain: one row per quarter."""
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing = REQUIRED_COLUMNS - set(raw.columns)
    if missing:
        raise ValueError(f"CPI file is missing columns: {sorted(missing)}")
    if set(raw["DATAFLOW"]) != {EXPECTED_DATAFLOW}:
        raise ValueError(f"Unexpected dataflow version: {sorted(set(raw['DATAFLOW']))}")
    if set(raw["FREQ"]) != {"Q"}:
        raise ValueError(f"Expected quarterly data only, got FREQ={sorted(set(raw['FREQ']))}")
    if raw["BASE_PERIOD"].nunique() != 1:
        raise ValueError("Mixed index bases in one file (rebase risk, see D6)")

    out = pd.DataFrame(
        {
            "quarter": raw["TIME_PERIOD"].map(_quarter_end),
            "cpi_index": pd.to_numeric(raw["OBS_VALUE"], errors="raise"),
        }
    )
    if out["quarter"].duplicated().any():
        raise ValueError("Duplicate quarters in CPI file")
    return out.sort_values("quarter").reset_index(drop=True)


# --------------------------------------------------------------------------- run
def run(force: bool = False) -> pd.DataFrame:
    return common.run_source(fetch, parse, RAW_DIR, OUTPUT, force)


if __name__ == "__main__":
    run()
