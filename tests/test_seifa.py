"""SEIFA (S09) parser tests on SYNTHETIC labelled SDMX CSV (real column layout and codes)."""

import csv
import io

import pytest

from extractors import seifa

HEADER = ["DATAFLOW", "LGA_2021: Local Government Areas - 2021", "SEIFAINDEXTYPE: Index Type",
          "SEIFA_MEASURE: Measure", "TIME_PERIOD: Time Period", "OBS_VALUE",
          "UNIT_MEASURE: Unit of Measure", "OBS_STATUS: Observation Status", "OBS_COMMENT: Observation Comment"]
INDEXES = ["IRSD: Index of Relative Socio-economic Disadvantage", "IRSAD: Index of Relative Socio-economic Advantage and Disadvantage",
           "IER: Index of Economic Resources", "IEO: Index of Education and Occupation"]
# 79 SYNTHETIC Victorian codes, one special area, and one NSW LGA that must be dropped
LGAS = [(f"2{i:03d}0", f"Synthetic {i}") for i in range(1, 80)] + [("29399", "Unincorporated Vic"), ("10050", "Albury")]


def _write(tmp_path, decile=5, lgas=LGAS, dataflow="ABS:ABS_SEIFA2021_LGA(1.1.0)", blank_special=True):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(HEADER)
    for code, name in lgas:
        for idx in INDEXES:
            w.writerow([dataflow, f"{code}: {name}", idx, "SCORE: Score", "2021", 1000, "SCORE: Score", "", ""])
            w.writerow([dataflow, f"{code}: {name}", idx, "RWSD: Rank within State or Territory - Decile", "2021",
                        decile, "RANK_DC: Rank Decile", "", ""])
    if blank_special:  # as the real API: special areas listed with blank period and value
        w.writerow([dataflow, "29499: No usual address (Vic.)", INDEXES[0], "RWSD: Rank within State or Territory - Decile",
                    "", "", "RANK_DC: Rank Decile", "", ""])
    path = tmp_path / "seifa.csv"
    path.write_text(buf.getvalue())
    return path


def test_keeps_victoria_only(tmp_path):
    df = seifa.parse(_write(tmp_path))
    assert df["lga_code"].nunique() == 80 and "10050" not in set(df.lga_code)
    assert list(df.columns) == ["lga_code", "lga_name", "index_code", "index_name", "measure_code", "measure", "value"]
    assert len(df) == 80 * 4 * 2


def test_rejects_bad_deciles_and_wrong_dataflow(tmp_path):
    with pytest.raises(ValueError, match="deciles"):
        seifa.parse(_write(tmp_path, decile=11))
    with pytest.raises(ValueError, match="dataflow"):
        seifa.parse(_write(tmp_path, dataflow="ABS:ABS_SEIFA2021_LGA(2.0.0)"))
    with pytest.raises(ValueError, match="LGAs"):
        seifa.parse(_write(tmp_path, lgas=LGAS[:10]))


def test_rejects_missing_score_for_real_lga(tmp_path):
    path = _write(tmp_path)
    lines = path.read_text().splitlines()
    i = next(n for n, l in enumerate(lines) if l.startswith("ABS") and "20010:" in l and "SCORE: Score,2021" in l)
    lines[i] = lines[i].replace("SCORE: Score,2021,1000", "SCORE: Score,2021,")  # SYNTHETIC gap
    path.write_text("\r\n".join(lines) + "\r\n")
    with pytest.raises(ValueError, match="Missing SEIFA scores"):
        seifa.parse(path)
