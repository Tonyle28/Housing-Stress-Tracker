"""S03 parser tests on a synthetic workbook that mimics the real layout (SYNTHETIC data)."""

import openpyxl
import pandas as pd
import pytest

from extractors import affordable

LGAS = [f"Synthetic LGA {i}" for i in range(79)]


def _workbook(tmp_path, share=0.25, sheets=affordable.DWELLING_TYPES, lgas=LGAS):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for name in sorted(sheets):
        ws = wb.create_sheet(name)
        ws["A1"] = "Affordable rental dwellings by Local Government Area"
        ws["FP1"] = 172  # stray cell, as in the real 1 bedroom sheet
        ws["A2"] = name
        for i, q in enumerate(["Mar 2000", "Jun 2000"]):
            for j, metric in enumerate(["Affordable", "Percent"]):
                ws.cell(2, 2 + 2 * i + j, q)
                ws.cell(3, 2 + 2 * i + j, metric)
        for r, lga in enumerate(lgas, start=4):
            ws.cell(r, 1, lga)
            ws.cell(r, 2, 10); ws.cell(r, 3, share); ws.cell(r, 4, "-"); ws.cell(r, 5, "-")
        end = 4 + len(lgas)
        for k, label in enumerate(["Table Total", None, "Metro", "Non-Metro", "Table Total"]):
            if label:
                ws.cell(end + k, 1, label); ws.cell(end + k, 2, 999); ws.cell(end + k, 3, 0.5)
    path = tmp_path / "s03.xlsx"
    wb.save(path)
    return path


def test_grain_and_values(tmp_path):
    df = affordable.parse(_workbook(tmp_path))
    assert len(df) == 79 * 5 * 2
    assert list(df.columns) == ["lga", "dwelling_type", "quarter", "affordable_lettings", "affordable_share", "is_suppressed"]
    assert not df.lga.isin(["Table Total", "Metro", "Non-Metro"]).any()
    row = df[(df.lga == "Synthetic LGA 0") & (df.quarter == pd.Timestamp("2000-03-31"))].iloc[0]
    assert row.affordable_lettings == 10 and row.affordable_share == 0.25 and not row.is_suppressed
    sup = df[df.quarter == pd.Timestamp("2000-06-30")]
    assert sup.is_suppressed.all() and sup.affordable_lettings.isna().all()


def test_rejects_percentages_and_missing_lgas(tmp_path):
    with pytest.raises(ValueError, match="0-1"):
        affordable.parse(_workbook(tmp_path, share=25))
    with pytest.raises(ValueError, match="79 LGAs"):
        affordable.parse(_workbook(tmp_path, lgas=LGAS[:70]))
    with pytest.raises(ValueError, match="sheets"):
        affordable.parse(_workbook(tmp_path, sheets={"1 bedroom", "All properties"}))
