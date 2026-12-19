"""Export the pulled (raw) and cleaned (dbt staging) data to Excel files for manual review.

Run from the repository root:  python scripts/export_for_review.py
Output goes to data/exports/ (git-ignored).
"""

from __future__ import annotations

import shutil
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "exports"
WAREHOUSE = ROOT / "data" / "warehouse" / "housing.duckdb"

README = [
    ("Sheet", "Meaning"),
    ("stg_rent", "S01 Homes Victoria median rents by LGA, after cleaning. One row per LGA x dwelling type x quarter."),
    ("stg_cpi", "S04 ABS CPI Melbourne, quarterly index. One row per quarter."),
    ("", ""),
    ("Column", "Meaning (stg_rent)"),
    ("region", "Homes Victoria region (forward-filled from the source, where it appears only on the first row)."),
    ("lga", "Local Government Area. 'Mornington Penin'a' was renamed 'Mornington Peninsula'."),
    ("dwelling_type", "As published: 1/2/3 bedroom flat, 2/3/4 bedroom house, All properties."),
    ("quarter", "Quarter-end date, e.g. 2026-06-30 = Jun 2026 quarter."),
    ("lettings_count", "Number of new lettings in the quarter. Blank = suppressed in the source ('-')."),
    ("median_rent_weekly", "Median weekly rent of new lettings, AU$. Blank = suppressed."),
    ("is_suppressed", "TRUE when the source cell was '-'. Blank values are NULL, never 0."),
    ("bedrooms", "Derived from dwelling_type. Blank for All properties."),
    ("property_type", "Derived from dwelling_type: flat, house or all."),
    ("", ""),
    ("Dropped rows", "Group Total, Table Total, Metro, Non-Metro and Victoria rows are removed (79 LGAs remain)."),
    ("CPI note", "cpi_index is the quarterly index (quarter average). Only the monthly Sep 2025 is exactly 100."),
]


def _style(ws, widths: dict[str, int]) -> None:
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for col_cells in ws.columns:
        letter = col_cells[0].column_letter
        ws.column_dimensions[letter].width = widths.get(str(col_cells[0].value), 16)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    # 1. Raw files exactly as pulled (copies, unchanged)
    for src_dir, pattern in (("s01_median_rents", "*.xlsx"), ("s04_cpi_melbourne", "*.csv")):
        for f in sorted((ROOT / "data" / "raw" / src_dir).glob(pattern)):
            target = OUT / f"RAW_{f.name}"
            shutil.copy2(f, target)
            print("raw   ->", target.relative_to(ROOT))

    # 2. Cleaned data = the dbt staging views
    con = duckdb.connect(str(WAREHOUSE), read_only=True)
    rent = con.sql("select * from stg_rent order by dwelling_type, lga, quarter").df()
    cpi = con.sql("select * from stg_cpi order by quarter").df()
    con.close()

    target = OUT / "CLEAN_staging_rent_and_cpi.xlsx"
    with pd.ExcelWriter(target, engine="openpyxl", datetime_format="yyyy-mm-dd", date_format="yyyy-mm-dd") as xw:
        pd.DataFrame(README).to_excel(xw, sheet_name="README", index=False, header=False)
        rent.to_excel(xw, sheet_name="stg_rent", index=False)
        cpi.to_excel(xw, sheet_name="stg_cpi", index=False)
        xw.sheets["README"].column_dimensions["A"].width = 22
        xw.sheets["README"].column_dimensions["B"].width = 110
        _style(xw.sheets["stg_rent"], {"region": 22, "lga": 22, "dwelling_type": 18})
        _style(xw.sheets["stg_cpi"], {"quarter": 14, "cpi_index": 12})
    print("clean ->", target.relative_to(ROOT), f"({len(rent):,} rent rows, {len(cpi):,} CPI rows)")

    export_mart()


def export_mart() -> None:
    """3. The mart: a latest-quarter overview plus every row."""
    con = duckdb.connect(str(WAREHOUSE), read_only=True)
    full = con.sql("select * from fct_real_rent_lga order by dwelling_type, lga, quarter").df()
    latest = con.sql("""
        select lga, region, median_rent_weekly, nominal_yoy, real_yoy, lettings_count, quarter
        from fct_real_rent_lga
        where dwelling_type = 'All properties' and quarter = base_quarter
        order by real_yoy desc nulls last, lga
    """).df()
    con.close()

    notes = [
        ("Sheet", "Meaning"),
        ("latest_all_properties", "Latest quarter, 'All properties', one row per LGA, highest real YoY first."),
        ("fct_real_rent_lga", "Full mart. One row per LGA x dwelling type x quarter."),
        ("", ""),
        ("median_rent_weekly", "Nominal median weekly rent of NEW lettings, AU$ (not what all tenants pay)."),
        ("real_rent_weekly", "Rent restated in the dollars of base_quarter using Melbourne CPI."),
        ("nominal_yoy", "Percent change vs the same quarter a year earlier. 4.62 means +4.62%."),
        ("real_yoy", "Same, after removing inflation. Above 0 = rent rose faster than inflation."),
        ("blank cells", "Suppressed in the source, or no value a year earlier. Never 0."),
    ]

    target = OUT / "MART_fct_real_rent_lga.xlsx"
    with pd.ExcelWriter(target, engine="openpyxl", datetime_format="yyyy-mm-dd", date_format="yyyy-mm-dd") as xw:
        pd.DataFrame(notes).to_excel(xw, sheet_name="README", index=False, header=False)
        latest.to_excel(xw, sheet_name="latest_all_properties", index=False)
        full.to_excel(xw, sheet_name="fct_real_rent_lga", index=False)
        xw.sheets["README"].column_dimensions["A"].width = 24
        xw.sheets["README"].column_dimensions["B"].width = 100
        _style(xw.sheets["latest_all_properties"], {"lga": 22, "region": 22, "median_rent_weekly": 20})
        _style(xw.sheets["fct_real_rent_lga"], {"region": 22, "lga": 22, "median_rent_weekly": 20})
    print("mart  ->", target.relative_to(ROOT), f"({len(full):,} rows, {len(latest)} LGAs in overview)")


if __name__ == "__main__":
    main()
