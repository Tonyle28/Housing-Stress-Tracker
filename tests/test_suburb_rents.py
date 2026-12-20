"""S02 parser tests on a synthetic workbook that mimics the real layout (SYNTHETIC data)."""

import openpyxl
import pandas as pd
import pytest

from extractors import suburb_rents

REGIONS = {f"Region {r}": [f"Area {r}-{i}" for i in range(15)] for r in range(10)}  # 150 groups


def _workbook(tmp_path, regions=REGIONS):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for name in sorted(suburb_rents.DWELLING_TYPES):
        ws = wb.create_sheet(name)
        ws["A1"] = "Moving annual median rent by suburb and town"
        ws["C1"] = "Lease commenced in year ending "
        ws["A2"] = name
        for i, q in enumerate(["Mar 2000", "Jun 2000"]):
            for j, metric in enumerate(["Count", "Median"]):
                ws.cell(2, 3 + 2 * i + j, q)
                ws.cell(3, 3 + 2 * i + j, metric)
        r = 4
        for region, areas in regions.items():
            for k, area in enumerate(areas):
                if k == 0:
                    ws.cell(r, 1, region)
                ws.cell(r, 2, area)
                ws.cell(r, 3, 100); ws.cell(r, 4, 400); ws.cell(r, 5, "-"); ws.cell(r, 6, "-")
                r += 1
            ws.cell(r, 2, "Group Total"); ws.cell(r, 3, 1500); ws.cell(r, 4, 400)
            r += 1
    path = tmp_path / "s02.xlsx"
    wb.save(path)
    return path


def test_grain_region_fill_and_suppression(tmp_path):
    df = suburb_rents.parse(_workbook(tmp_path))
    assert len(df) == 150 * 7 * 2
    assert "Group Total" not in set(df.suburb_group)
    assert set(df.loc[df.suburb_group == "Area 3-7", "region"]) == {"Region 3"}
    row = df[(df.suburb_group == "Area 0-0") & (df.quarter == pd.Timestamp("2000-03-31"))].iloc[0]
    assert row.lettings_count_12m == 100 and row.median_rent_weekly_12m == 400 and not row.is_suppressed
    assert df[df.quarter == pd.Timestamp("2000-06-30")].is_suppressed.all()


def test_rejects_too_few_areas(tmp_path):
    small = {"Region 0": [f"Area {i}" for i in range(20)]}
    with pytest.raises(ValueError, match="suburb groups"):
        suburb_rents.parse(_workbook(tmp_path, regions=small))
