"""WPI parser tests on small synthetic SDMX CSV files (SYNTHETIC numbers, real column layout)."""

import pandas as pd
import pytest

from extractors import wpi

HEADER = (
    "DATAFLOW,MEASURE,INDEX,SECTOR,INDUSTRY,TSEST,REGION,FREQ,TIME_PERIOD,OBS_VALUE,"
    "UNIT_MEASURE,BASE_PERIOD,OBS_STATUS,OBS_COMMENT"
)


def _row(period, value, dataflow="ABS:WPI(1.2.0)", tsest="10", region="2"):
    return f"{dataflow},1,THRPEB,7,TOT,{tsest},{region},Q,{period},{value},IN,,,"


def _write(tmp_path, rows):
    path = tmp_path / "wpi.csv"
    path.write_bytes(("\r\n".join([HEADER, *rows]) + "\r\n").encode())  # the API uses CRLF
    return path


BASE_ROWS = [_row("2008-Q3", 98.7), _row("2008-Q4", 99.8), _row("2009-Q1", 100.5), _row("2009-Q2", 101.0)]


def test_parse_sorts_and_maps_quarter_end(tmp_path):
    df = wpi.parse(_write(tmp_path, [_row("2026-Q3", 163.9), *BASE_ROWS[::-1]]))
    assert list(df.columns) == ["quarter", "wpi_index"]
    assert df["quarter"].iloc[0] == pd.Timestamp("2008-09-30")
    assert df["quarter"].iloc[-1] == pd.Timestamp("2026-09-30")
    assert df["wpi_index"].iloc[-1] == 163.9


def test_rejects_other_series(tmp_path):
    with pytest.raises(ValueError, match="TSEST"):
        wpi.parse(_write(tmp_path, [_row("2026-Q3", 160.0, tsest="20")]))
    with pytest.raises(ValueError, match="REGION"):
        wpi.parse(_write(tmp_path, [_row("2026-Q3", 160.0, region="AUS")]))
    with pytest.raises(ValueError, match="dataflow"):
        wpi.parse(_write(tmp_path, [_row("2026-Q3", 160.0, dataflow="ABS:WPI(2.0.0)")]))


def test_rejects_rebased_index_and_duplicates(tmp_path):
    rebased = [_row(q, v / 1.5) for q, v in [("2008-Q3", 98.7), ("2008-Q4", 99.8), ("2009-Q1", 100.5), ("2009-Q2", 101.0)]]
    with pytest.raises(ValueError, match="rebased"):
        wpi.parse(_write(tmp_path, rebased))
    with pytest.raises(ValueError, match="Duplicate"):
        wpi.parse(_write(tmp_path, [_row("2026-Q3", 163.9), _row("2026-Q3", 164.0)]))
