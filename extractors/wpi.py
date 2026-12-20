"""S08 extractor: ABS Wage Price Index, Victoria (quarterly).

Layout notes: docs/sources/S08_wpi_layout.md

    fetch()  -> download the quarterly series (CSV) to data/raw/ and update the manifest
    parse()  -> SDMX CSV -> tidy DataFrame (quarter end date, index value)
    run()    -> fetch + parse + write Parquet to data/landing/

Run:  python -m extractors.wpi

Series: total hourly rates of pay excluding bonuses, private and public sector, all industries,
Original, Victoria. ABS publishes no seasonally adjusted series for states, so Original it is;
compare like with like (same quarter a year apart). Index base: financial year 2008-09 = 100.
Used with rents for affordability: wages vs rents, both quarterly.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from extractors import common

DATAFLOW = common.source_config("S08")["dataflow"]
SERIES_KEY = common.source_config("S08")["key"]
EXPECTED_DATAFLOW = "ABS:WPI(1.2.0)"
RAW_DIR = common.RAW_ROOT / "s08_wpi_vic"
OUTPUT = common.LANDING_DIR / "s08_wpi_vic.parquet"

REQUIRED_COLUMNS = {"DATAFLOW", "MEASURE", "INDEX", "SECTOR", "INDUSTRY", "TSEST", "REGION",
                    "FREQ", "TIME_PERIOD", "OBS_VALUE"}
EXPECTED_DIMENSIONS = {"MEASURE": "1", "INDEX": "THRPEB", "SECTOR": "7", "INDUSTRY": "TOT",
                       "TSEST": "10", "REGION": "2", "FREQ": "Q"}
BASE_QUARTERS = ["2008-Q3", "2008-Q4", "2009-Q1", "2009-Q2"]  # financial year 2008-09 = 100


# --------------------------------------------------------------------------- fetch
def fetch() -> tuple[Path, bool]:
    """Download the full quarterly series. Returns (path, changed_since_last_download)."""
    content = common.abs_csv(DATAFLOW, SERIES_KEY)
    meta = {
        "dataflow": DATAFLOW,
        "series_key": SERIES_KEY,
        "source_url": common.abs_url(DATAFLOW, SERIES_KEY),
    }
    return common.save_raw(RAW_DIR, content, "wpi_vic_q", ".csv", meta)


# --------------------------------------------------------------------------- parse
def parse(path: Path) -> pd.DataFrame:
    """SDMX CSV -> tidy table. Grain: one row per quarter."""
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    raw.columns = raw.columns.str.strip()
    missing = REQUIRED_COLUMNS - set(raw.columns)
    if missing:
        raise ValueError(f"WPI file is missing columns: {sorted(missing)}")
    if set(raw["DATAFLOW"]) != {EXPECTED_DATAFLOW}:
        raise ValueError(f"Unexpected dataflow version: {sorted(set(raw['DATAFLOW']))}")
    for column, expected in EXPECTED_DIMENSIONS.items():
        if set(raw[column]) != {expected}:
            raise ValueError(f"Expected {column}={expected} only, got {sorted(set(raw[column]))}")

    out = pd.DataFrame(
        {
            "quarter": raw["TIME_PERIOD"].map(common.abs_quarter_end),
            "wpi_index": pd.to_numeric(raw["OBS_VALUE"].str.strip(), errors="raise"),
        }
    )
    if out["quarter"].duplicated().any():
        raise ValueError("Duplicate quarters in WPI file")
    out = out.sort_values("quarter").reset_index(drop=True)

    base = out[out["quarter"].isin([common.abs_quarter_end(q) for q in BASE_QUARTERS])]["wpi_index"]
    if len(base) == 4 and abs(base.mean() - 100) > 0.5:
        raise ValueError(f"2008-09 average is {base.mean():.2f}, not 100: the index was rebased")
    return out


# --------------------------------------------------------------------------- run
def run(force: bool = False) -> pd.DataFrame:
    return common.run_source(fetch, parse, RAW_DIR, OUTPUT, force)


if __name__ == "__main__":
    run()
