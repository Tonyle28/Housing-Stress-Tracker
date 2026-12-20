"""S02 extractor: Homes Victoria "Moving annual median rent by suburb and town" (quarterly).

Layout notes: docs/sources/S02_S03_homes_vic_layout.md

Each quarter's figure is the median weekly rent of new lettings over the 12 months ending that
quarter (a moving annual median), not the quarter alone like S01. Areas are Homes Victoria's own
suburb groups (e.g. 'Bulleen-Templestowe-Doncaster') in 13 regions; they are not ABS suburbs and
do not nest in LGAs. Mapping them to ABS suburbs/LGAs is Phase 1.5 work (Rent Finder, S24).

Run:  python -m extractors.suburb_rents
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from extractors import common, homes_vic

DATASET_ID = common.source_config("S02")["dataset_id"]
RAW_DIR = common.RAW_ROOT / "s02_suburb_rents"
OUTPUT = common.LANDING_DIR / "s02_moving_annual_rent_suburb.parquet"
NON_AREA = {"Group Total", "Table Total", "Victoria", "Metro", "Non-Metro"}
DWELLING_TYPES = {"1 bedroom flat", "2 bedroom flat", "3 bedroom flat",
                  "2 bedroom house", "3 bedroom house", "4 bedroom house", "All properties"}
MIN_AREAS = 140  # 146 suburb groups in the Jun 2026 file


def fetch() -> tuple[Path, bool]:
    return homes_vic.fetch_latest(DATASET_ID, RAW_DIR, "moving_annual_rents_suburb")


def _parse_sheet(raw: pd.DataFrame, dwelling_type: str) -> pd.DataFrame:
    long = homes_vic.wide_to_long(raw, {0: "region", 1: "suburb_group"}, key_col=1, drop=NON_AREA, ffill=(0,))
    wide = homes_vic.pivot_metrics(long, ["region", "suburb_group", "quarter"])
    out = pd.DataFrame({
        "region": wide["region"].astype(str).str.strip(),
        "suburb_group": wide["suburb_group"].astype(str).str.strip(),
        "dwelling_type": dwelling_type,
        "quarter": wide["quarter"],
        "lettings_count_12m": pd.to_numeric(wide["count"], errors="coerce").astype("Int64"),
        "median_rent_weekly_12m": pd.to_numeric(wide["median"], errors="coerce").astype("Int64"),
    })
    out["is_suppressed"] = (wide["count"] == homes_vic.SUPPRESSED) | (wide["median"] == homes_vic.SUPPRESSED)
    return out


def parse(path: Path) -> pd.DataFrame:
    """Wide workbook -> tidy table. Grain: suburb group x dwelling type x quarter."""
    sheets = pd.read_excel(path, sheet_name=None, header=None)
    names = {n.strip() for n in sheets}
    if names != DWELLING_TYPES:
        raise ValueError(f"Unexpected sheets: {sorted(names)}")
    out = pd.concat([_parse_sheet(df, n.strip()) for n, df in sheets.items()], ignore_index=True)
    if out["suburb_group"].nunique() < MIN_AREAS:
        raise ValueError(f"Only {out['suburb_group'].nunique()} suburb groups, expected about 146")
    # a suburb group name is unique across regions, so it can be the key
    if out.groupby("suburb_group")["region"].nunique().max() > 1:
        raise ValueError("A suburb group appears in more than one region")
    if out.duplicated(["suburb_group", "dwelling_type", "quarter"]).any():
        raise ValueError("Duplicate suburb group x dwelling type x quarter rows")
    return out.sort_values(["dwelling_type", "suburb_group", "quarter"]).reset_index(drop=True)


def run(force: bool = False) -> pd.DataFrame:
    return common.run_source(fetch, parse, RAW_DIR, OUTPUT, force)


if __name__ == "__main__":
    run()
