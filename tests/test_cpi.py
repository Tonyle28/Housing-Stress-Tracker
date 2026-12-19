"""CPI parser tests on small synthetic SDMX CSV files (SYNTHETIC numbers, real column layout)."""

import pandas as pd
import pytest

from extractors import cpi

HEADER = (
    "DATAFLOW,MEASURE,INDEX,TSEST,REGION,FREQ,TIME_PERIOD,OBS_VALUE,"
    "UNIT_MEASURE,OBS_STATUS,DECIMALS,OBS_COMMENT,BASE_PERIOD"
)


def _row(period, value, dataflow="ABS:CPI(2.0.0)", freq="Q", base="25"):
    return f"{dataflow},1,10001,10,2,{freq},{period},{value},IN,,,,{base}"


def _write(tmp_path, rows):
    path = tmp_path / "cpi.csv"
    path.write_text("\n".join([HEADER, *rows]) + "\n")
    return path


def test_parse_sorts_and_maps_quarter_end(tmp_path):
    # the ABS API returns rows in no particular order
    path = _write(tmp_path, [_row("2025-Q4", 101.0), _row("2025-Q1", 98.0), _row("2025-Q3", 100.0)])
    df = cpi.parse(path)
    assert list(df.columns) == ["quarter", "cpi_index"]
    assert df["quarter"].tolist() == [
        pd.Timestamp("2025-03-31"), pd.Timestamp("2025-09-30"), pd.Timestamp("2025-12-31"),
    ]
    assert df["cpi_index"].tolist() == [98.0, 100.0, 101.0]


def test_quarter_end_dates_match_rent_convention():
    assert cpi._quarter_end("2026-Q2") == pd.Timestamp("2026-06-30")
    assert cpi._quarter_end("1948-Q3") == pd.Timestamp("1948-09-30")


def test_rejects_other_dataflow_version(tmp_path):
    path = _write(tmp_path, [_row("2025-Q1", 98.0, dataflow="ABS:CPI(3.0.0)")])
    with pytest.raises(ValueError, match="dataflow"):
        cpi.parse(path)


def test_rejects_mixed_base_periods(tmp_path):
    path = _write(tmp_path, [_row("2025-Q1", 98.0, base="25"), _row("2025-Q2", 99.0, base="12")])
    with pytest.raises(ValueError, match="bases"):
        cpi.parse(path)


def test_rejects_non_quarterly_and_duplicates(tmp_path):
    with pytest.raises(ValueError, match="quarterly"):
        cpi.parse(_write(tmp_path, [_row("2025-09", 100.0, freq="M")]))
    with pytest.raises(ValueError, match="Duplicate"):
        cpi.parse(_write(tmp_path, [_row("2025-Q1", 98.0), _row("2025-Q1", 98.5)]))
