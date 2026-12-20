"""S01 extractor: Homes Victoria "Quarterly median rents by LGA".

Layout notes: docs/sources/S01_median_rents_layout.md

    fetch()  -> download the latest XLSX to data/raw/ and update the manifest
    parse()  -> wide Excel workbook -> tidy DataFrame
    run()    -> fetch + parse + write Parquet to data/landing/

Run:  python -m extractors.rent
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from extractors import common, homes_vic

DATASET_ID = common.source_config("S01")["dataset_id"]
RAW_DIR = common.RAW_ROOT / "s01_median_rents"
OUTPUT = common.LANDING_DIR / "s01_median_rent_lga.parquet"

# Rows in column B that are subtotals, not LGAs.
NON_LGA = {"Group Total", "Table Total", "Metro", "Non-Metro", "Victoria"}
SUPPRESSED = homes_vic.SUPPRESSED

# kept under these names for tests and callers
_quarter_end = homes_vic.quarter_end
latest_resource = homes_vic.latest_resource


# --------------------------------------------------------------------------- fetch
def fetch() -> tuple[Path, bool]:
    """Download the newest file. Returns (path, changed_since_last_download)."""
    return homes_vic.fetch_latest(DATASET_ID, RAW_DIR, "median_rents_lga")


# --------------------------------------------------------------------------- parse
def _parse_sheet(raw: pd.DataFrame, dwelling_type: str) -> pd.DataFrame:
    """raw = sheet read with header=None. Col A region (first row only), col B LGA, then Count/Median."""
    long = homes_vic.wide_to_long(raw, {0: "region", 1: "lga"}, key_col=1, drop=NON_LGA, ffill=(0,))
    wide = homes_vic.pivot_metrics(long, ["region", "lga", "quarter"])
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
    return common.run_source(fetch, parse, RAW_DIR, OUTPUT, force)


if __name__ == "__main__":
    run()
