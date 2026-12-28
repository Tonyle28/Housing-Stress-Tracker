"""Parser tests on a tiny synthetic workbook that mimics the real S01 layout (SYNTHETIC data)."""

import openpyxl
import pandas as pd
import pytest

from extractors import rent


def _make_sheet(ws, dwelling: str):
    ws["A1"] = "Quarterly median rents by Local Government Area"
    ws["A2"] = dwelling
    for i, q in enumerate(["Jun 1999", "Sep 1999"]):
        ws.cell(2, 3 + 2 * i, q)
        ws.cell(2, 4 + 2 * i, q)
        ws.cell(3, 3 + 2 * i, "Count")
        ws.cell(3, 4 + 2 * i, "Median")
    rows = [
        ("Region A", "Alpha", 10, 100, "-", "-"),
        (None, "Beta", 20, 200, 21, 210),
        (None, "Group Total", 30, 150, 21, 210),
        ("Region B", "Hume", 5, 300, 6, 310),
        (None, "Group Total", 5, 300, 6, 310),
        ("Table Total", "Victoria", 35, 160, 27, 220),
        (None, None, None, None, None, None),
        ("METRO NON-METRO", "Metro", 25, 200, 27, 220),
        (None, "Victoria", 35, 160, 27, 220),
    ]
    for r, row in enumerate(rows, start=4):
        for c, v in enumerate(row, start=1):
            if v is not None:
                ws.cell(r, c, v)


@pytest.fixture()
def workbook(tmp_path):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for name in ("1 bedroom flat", "All properties"):
        _make_sheet(wb.create_sheet(name), name)
    path = tmp_path / "synthetic.xlsx"
    wb.save(path)
    return path


def test_grain_and_columns(workbook):
    df = rent.parse(workbook)
    # 3 LGAs x 2 quarters x 2 dwelling types
    assert len(df) == 12
    assert not df.duplicated(["dwelling_type", "lga", "quarter"]).any()
    assert list(df.columns) == [
        "region", "lga", "dwelling_type", "quarter",
        "lettings_count", "median_rent_weekly", "is_suppressed",
    ]


def test_totals_removed_and_region_filled(workbook):
    df = rent.parse(workbook)
    assert set(df["lga"]) == {"Alpha", "Beta", "Hume"}
    assert set(df.loc[df["lga"] == "Beta", "region"]) == {"Region A"}
    assert set(df.loc[df["lga"] == "Hume", "region"]) == {"Region B"}


def test_suppressed_is_null_not_zero(workbook):
    df = rent.parse(workbook)
    row = df[(df.lga == "Alpha") & (df.quarter == pd.Timestamp("1999-09-30"))
             & (df.dwelling_type == "All properties")].iloc[0]
    assert pd.isna(row["median_rent_weekly"]) and pd.isna(row["lettings_count"])
    assert bool(row["is_suppressed"])
    ok = df[(df.lga == "Beta") & (df.quarter == pd.Timestamp("1999-06-30"))].iloc[0]
    assert ok["median_rent_weekly"] == 200 and ok["lettings_count"] == 20
    assert not bool(ok["is_suppressed"])


def test_quarter_end_dates():
    assert rent._quarter_end("Jun 1999") == pd.Timestamp("1999-06-30")
    assert rent._quarter_end("Sept 2024") == pd.Timestamp("2024-09-30")
    assert rent._quarter_end("Mar 2026") == pd.Timestamp("2026-03-31")
    assert rent._quarter_end("Dec2013") == pd.Timestamp("2013-12-31")  # missing space, as in the real S03 file
    with pytest.raises(ValueError):
        rent._quarter_end("2026 Q2")


def test_latest_resource_picks_newest_xlsx():
    package = {"resources": [
        {"format": "XLSX", "name": "Median Rents by LGA Dec 2025", "url": "https://x/dec-2025"},
        {"format": "XLSX", "name": "Median Rents by LGA Sept 2024", "url": "https://x/sep-2024"},
        {"format": "XLSX", "name": "", "url": "https://x/quarterly-median-rents-local-government-area-june-quarter-2026"},
        {"format": "PDF", "name": "Median Rents Dec 2030", "url": "https://x/pdf"},
    ]}
    assert rent.latest_resource(package)["url"].endswith("june-quarter-2026")
