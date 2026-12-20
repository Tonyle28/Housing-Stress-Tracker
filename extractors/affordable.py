"""S03 extractor: Homes Victoria "Affordable rental dwellings by LGA" (quarterly).

Layout notes: docs/sources/S02_S03_homes_vic_layout.md

A new letting is "affordable" if a household on Centrelink income would pay no more than 30% of
gross income in rent. Per quarter the file gives the number of affordable new lettings and their
share of all new lettings. Same family and wide layout as S01 (see extractors/homes_vic.py),
but the LGA is in column A and there is no region column.

Run:  python -m extractors.affordable
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from extractors import common, homes_vic

DATASET_ID = common.source_config("S03")["dataset_id"]
RAW_DIR = common.RAW_ROOT / "s03_affordable_lettings"
OUTPUT = common.LANDING_DIR / "s03_affordable_lettings_lga.parquet"
NON_LGA = {"Table Total", "Metro", "Non-Metro", "Victoria", "Group Total"}
DWELLING_TYPES = {"1 bedroom", "2 bedroom", "3 bedroom", "4+ bedroom", "All properties"}
N_LGAS = 79


def fetch() -> tuple[Path, bool]:
    return homes_vic.fetch_latest(DATASET_ID, RAW_DIR, "affordable_lettings_lga")


def _parse_sheet(raw: pd.DataFrame, dwelling_type: str) -> pd.DataFrame:
    long = homes_vic.wide_to_long(raw, {0: "lga"}, key_col=0, drop=NON_LGA)
    wide = homes_vic.pivot_metrics(long, ["lga", "quarter"])
    if not {"affordable", "percent"} <= set(wide.columns):
        raise ValueError(f"{dwelling_type}: expected Affordable/Percent columns, got {list(wide.columns)}")
    out = pd.DataFrame({
        "lga": wide["lga"].astype(str).str.strip(),
        "dwelling_type": dwelling_type,
        "quarter": wide["quarter"],
        "affordable_lettings": pd.to_numeric(wide["affordable"], errors="coerce").astype("Int64"),
        "affordable_share": pd.to_numeric(wide["percent"], errors="coerce"),
    })
    out["is_suppressed"] = (wide["affordable"] == homes_vic.SUPPRESSED) | (wide["percent"] == homes_vic.SUPPRESSED)
    return out


def parse(path: Path) -> pd.DataFrame:
    """Wide workbook -> tidy table. Grain: LGA x dwelling type x quarter."""
    sheets = pd.read_excel(path, sheet_name=None, header=None)
    names = {n.strip() for n in sheets}
    if names != DWELLING_TYPES:
        raise ValueError(f"Unexpected sheets: {sorted(names)}")
    out = pd.concat([_parse_sheet(df, n.strip()) for n, df in sheets.items()], ignore_index=True)
    if out["lga"].nunique() != N_LGAS:
        raise ValueError(f"Expected {N_LGAS} LGAs, got {out['lga'].nunique()}")
    if out.duplicated(["lga", "dwelling_type", "quarter"]).any():
        raise ValueError("Duplicate LGA x dwelling type x quarter rows")
    share = out["affordable_share"].dropna()
    if not share.between(0, 1).all():
        raise ValueError("affordable_share outside 0-1 (the file stores shares, not percentages)")
    if (out["affordable_lettings"].dropna() < 0).any():
        raise ValueError("Negative affordable lettings")
    return out.sort_values(["dwelling_type", "lga", "quarter"]).reset_index(drop=True)


def run(force: bool = False) -> pd.DataFrame:
    return common.run_source(fetch, parse, RAW_DIR, OUTPUT, force)


if __name__ == "__main__":
    run()
