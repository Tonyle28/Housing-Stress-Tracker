"""S09 extractor: ABS SEIFA 2021 by LGA (2021 boundaries), Victoria only.

Layout notes: docs/sources/S09_S11_seifa_boundaries_layout.md

SEIFA ranks areas by socio-economic advantage/disadvantage from the 2021 Census. Four indexes:
IRSD (disadvantage; the main one for this project), IRSAD, IER (economic resources), IEO
(education and occupation). The dataflow has no state dimension, so the whole country is
downloaded (~25k rows) and Victorian LGAs (codes 2xxxx) are kept. A single point in time.

Run:  python -m extractors.seifa
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from extractors import common

DATAFLOW = common.source_config("S09")["dataflow"]
EXPECTED_DATAFLOW = "ABS:ABS_SEIFA2021_LGA(1.1.0)"
RAW_DIR = common.RAW_ROOT / "s09_seifa_2021"
OUTPUT = common.LANDING_DIR / "s09_seifa_2021_lga.parquet"
INDEXES = {"IRSD", "IRSAD", "IER", "IEO"}
MIN_LGAS = 79


def fetch() -> tuple[Path, bool]:
    content = common.abs_csv(DATAFLOW, "all", labels=True)
    meta = {"dataflow": DATAFLOW, "source_url": common.abs_url(DATAFLOW, "all")}
    return common.save_raw(RAW_DIR, content, "seifa_2021_lga", ".csv", meta)


def _split(series: pd.Series) -> tuple[pd.Series, pd.Series]:
    parts = series.str.split(": ", n=1, expand=True)
    if parts.shape[1] != 2 or parts[1].isna().any():
        raise ValueError(f"Expected 'code: label' values, got e.g. {series.iloc[0]!r}")
    return parts[0].str.strip(), parts[1].str.strip()


def parse(path: Path) -> pd.DataFrame:
    """Labelled SDMX CSV -> long table, Victorian LGAs only. Grain: LGA x index x measure."""
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    raw.columns = [c.split(":")[0].strip() for c in raw.columns]
    needed = {"DATAFLOW", "LGA_2021", "SEIFAINDEXTYPE", "SEIFA_MEASURE", "TIME_PERIOD", "OBS_VALUE"}
    if missing := needed - set(raw.columns):
        raise ValueError(f"SEIFA file is missing columns: {sorted(missing)}")
    if set(raw["DATAFLOW"]) != {EXPECTED_DATAFLOW}:
        raise ValueError(f"Unexpected dataflow: {sorted(set(raw['DATAFLOW']))}")
    # The ABS lists special areas (no usual address, migratory) with blank period and value: drop them
    raw = raw[~((raw["TIME_PERIOD"] == "") & (raw["OBS_VALUE"].str.strip() == ""))]
    if set(raw["TIME_PERIOD"]) != {"2021"}:
        raise ValueError(f"Expected 2021 only, got {sorted(set(raw['TIME_PERIOD']))}")

    out = pd.DataFrame()
    out["lga_code"], out["lga_name"] = _split(raw["LGA_2021"])
    out["index_code"], out["index_name"] = _split(raw["SEIFAINDEXTYPE"])
    out["measure_code"], out["measure"] = _split(raw["SEIFA_MEASURE"])
    out["value"] = pd.to_numeric(raw["OBS_VALUE"], errors="coerce")  # blank where ABS has no score
    out = out[out["lga_code"].str.fullmatch(r"2\d{4}")].copy()

    if set(out["index_code"]) != INDEXES:
        raise ValueError(f"Unexpected SEIFA indexes: {sorted(set(out['index_code']))}")
    real = out.loc[~out["lga_code"].str.startswith("29"), "lga_code"].nunique()
    if real < MIN_LGAS:
        raise ValueError(f"Only {real} Victorian LGAs in SEIFA, expected {MIN_LGAS}")
    keys = ["lga_code", "index_code", "measure_code"]
    if out.duplicated(keys).any():
        raise ValueError("Duplicate SEIFA rows")
    scores = out[(out["measure_code"] == "SCORE") & ~out["lga_code"].str.startswith("29")]
    if scores["value"].isna().any():
        raise ValueError(f"Missing SEIFA scores for LGAs {sorted(scores[scores.value.isna()].lga_code.unique())}")
    deciles = out[out["measure_code"].isin(["RWAD", "RWSD"])]["value"].dropna()
    if not deciles.between(1, 10).all():
        raise ValueError("SEIFA deciles outside 1-10")
    return out.sort_values(keys).reset_index(drop=True)


def run(force: bool = False) -> pd.DataFrame:
    return common.run_source(fetch, parse, RAW_DIR, OUTPUT, force)


if __name__ == "__main__":
    run()
