"""Census (S05/S06) parser tests on SYNTHETIC labelled SDMX CSV (real column layout and code labels)."""

import csv
import io

import pytest

from extractors import census

# 79 SYNTHETIC LGA codes in the Victorian range, plus one special area (29xxx)
LGAS = [(f"2{i:03d}0", f"Synthetic LGA {i}") for i in range(1, 80)] + [("29399", "Unincorporated Vic")]
FIXED = ["LGA2021: Local Government Areas (2021)", "2: Victoria", "2021"]


def _write(tmp_path, table, header_dims, rows, dataflow=None):
    flow = dataflow or census._expected_dataflow(table)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(["DATAFLOW", *header_dims, "REGION: Region", "REGION_TYPE: Region Type",
                "STATE: State", "TIME_PERIOD: Time Period", "OBS_VALUE"])
    for dims, (code, name), value in rows:
        w.writerow([flow, *dims, f"{code}: {name}", *FIXED, value])
    path = tmp_path / f"{table}.csv"
    path.write_text(buf.getvalue())
    return path


def _g02(tmp_path, **kw):
    rows = [(["4: Median total household income ($/weekly)"], lga, 1500 + n)
            for n, lga in enumerate(LGAS)]
    rows += [(["6: Median rent ($/weekly)"], lga, 400) for lga in LGAS]
    return _write(tmp_path, "G02", ["MEDAVG: Median/Average"], rows, **kw)


def _g37(tmp_path, renters=30):
    rows = []
    for lga in LGAS:
        for struct in ["_T: Total", "2: Semi-detached, row or terrace house, townhouse etc."]:
            parts = {"1: Owned outright": 40, "2: Owned with a mortgage": 30,
                     "3: Rented: Real estate agent": renters, "R_T: Rented: Total": renters}
            total = sum(v for k, v in parts.items() if not k.startswith("R_T"))
            for tenure, v in [("_T: Total", total), *parts.items()]:
                rows.append(([tenure, struct], lga, v))
    return _write(tmp_path, "G37", ["TENLLD: Tenure and landlord type", "STRD: Dwelling structure"], rows)


def test_g02_splits_codes_and_labels(tmp_path):
    df = census.parse(_g02(tmp_path), "G02")
    assert list(df.columns) == ["lga_code", "lga_name", "measure_code", "measure", "value"]
    assert df["lga_code"].nunique() == 80 and len(df) == 160
    row = df[(df.lga_code == "20010") & (df.measure_code == "4")].iloc[0]
    assert row.lga_name == "Synthetic LGA 1" and row.measure == "Median total household income ($/weekly)"


def test_g37_quoted_labels_and_subtotal_excluded_from_check(tmp_path):
    df = census.parse(_g37(tmp_path), "G37")
    assert "Semi-detached, row or terrace house, townhouse etc." in set(df.dwelling_structure)
    assert set(df.tenure_code) == {"_T", "1", "2", "3", "R_T"}


def test_rejects_categories_that_do_not_add_up(tmp_path):
    path = _g37(tmp_path)
    rows = path.read_text().splitlines()
    i = next(n for n, l in enumerate(rows) if "_T: Total,_T: Total,20010" in l)
    rows[i] = rows[i].rsplit(",", 1)[0] + ",5000"  # SYNTHETIC: total far from its parts
    path.write_text("\r\n".join(rows) + "\r\n")
    with pytest.raises(ValueError, match="add up"):
        census.parse(path, "G37")


def test_rejects_wrong_dataflow_and_too_few_lgas(tmp_path):
    with pytest.raises(ValueError, match="dataflow"):
        census.parse(_g02(tmp_path, dataflow="ABS:C21_G02_LGA(2.0.0)"), "G02")
    rows = [(["6: Median rent ($/weekly)"], lga, 400) for lga in LGAS[:10]]
    with pytest.raises(ValueError, match="LGAs"):
        census.parse(_write(tmp_path, "G02", ["MEDAVG: Median/Average"], rows), "G02")
