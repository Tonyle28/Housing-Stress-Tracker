"""S05/S06 extractor: ABS Census 2021 tables by LGA (2021 boundaries), Victoria only.

Layout notes: docs/sources/S05_S06_census_layout.md

    S05: G02 selected medians and averages (household income, rent, mortgage, ...)
    S06: G33 household income bands, G37 tenure and landlord type, G40 rent bands

Run:  python -m extractors.census            (all four tables)
      python -m extractors.run --only S05    (tables listed in sources.yml)

Census is a single point in time (August 2021). The data never changes, so after the first
download every run is a no-op. Cells are randomly perturbed by the ABS for privacy, so parts
do not add up exactly to totals; checks allow for that. Region names are the ABS's 2021 names
(e.g. 'Moreland', not 'Merri-bek'); staging harmonises them to the rent data's names.
"""

from __future__ import annotations

from functools import partial
from pathlib import Path

import pandas as pd

from extractors import common

# dims: SDMX dimension -> column stem (two columns: <stem>_code, <stem>)
# totals: (dimension whose categories add up, its total code, codes that are not leaves)
TABLES: dict[str, dict] = {
    "G02": {
        "dataflow": "ABS,C21_G02_LGA,1.0.0", "key": "..LGA2021.2", "output": "s05_census_g02",
        "dims": {"MEDAVG": "measure"}, "value": "value", "totals": None,
    },
    "G33": {
        "dataflow": "ABS,C21_G33_LGA,1.0.0", "key": "...LGA2021.2", "output": "s06_census_g33",
        "dims": {"HIND": "income_band", "HHCD": "household_composition"}, "value": "households",
        "totals": ("HIND", "_T", {"_T"}),
    },
    "G37": {
        "dataflow": "ABS,C21_G37_LGA,1.0.0", "key": "...LGA2021.2", "output": "s06_census_g37",
        "dims": {"TENLLD": "tenure", "STRD": "dwelling_structure"}, "value": "dwellings",
        "totals": ("TENLLD", "_T", {"_T", "R_T"}),  # R_T = all renters, a subtotal
    },
    "G40": {
        "dataflow": "ABS,C21_G40_LGA,1.0.0", "key": "...LGA2021.2", "output": "s06_census_g40",
        "dims": {"RNTRD": "rent_band", "LLDD": "landlord"}, "value": "households",
        "totals": ("RNTRD", "_T", {"_T"}),
    },
}
FIXED = {"REGION_TYPE": "LGA2021", "STATE": "2", "TIME_PERIOD": "2021"}
MIN_LGAS = 79  # real Victorian LGAs (codes 2xxxx except 29xxx, which are special areas)


def _expected_dataflow(table: str) -> str:
    agency, flow, version = TABLES[table]["dataflow"].split(",")
    return f"{agency}:{flow}({version})"


# --------------------------------------------------------------------------- fetch
def fetch(table: str) -> tuple[Path, bool]:
    cfg = TABLES[table]
    content = common.abs_csv(cfg["dataflow"], cfg["key"], labels=True)
    meta = {"dataflow": cfg["dataflow"], "key": cfg["key"],
            "source_url": common.abs_url(cfg["dataflow"], cfg["key"])}
    return common.save_raw(common.RAW_ROOT / f"census_{table.lower()}", content,
                           f"census_{table.lower()}_vic", ".csv", meta)


# --------------------------------------------------------------------------- parse
def _split(series: pd.Series) -> tuple[pd.Series, pd.Series]:
    """'24600: Melbourne' -> ('24600', 'Melbourne'). Labels may contain ': ' or commas."""
    parts = series.str.split(": ", n=1, expand=True)
    if parts.shape[1] != 2 or parts[1].isna().any():
        raise ValueError(f"Expected 'code: label' values, got e.g. {series.iloc[0]!r}")
    return parts[0].str.strip(), parts[1].str.strip()


def _check_totals(df: pd.DataFrame, table: str) -> None:
    """Leaves should add up to the total. ABS perturbation moves cells a little, so only
    gaps above max(50, 5%) are treated as errors (a wrong key or a changed classification)."""
    dim, total_code, not_leaf = TABLES[table]["totals"]
    stem = TABLES[table]["dims"][dim]
    value = TABLES[table]["value"]
    others = [f"{s}_code" for d, s in TABLES[table]["dims"].items() if d != dim]
    keys = ["lga_code", *others]
    totals = df[df[f"{stem}_code"] == total_code].set_index(keys)[value]
    leaves = df[~df[f"{stem}_code"].isin(not_leaf)].groupby(keys)[value].sum()
    gap = (totals - leaves.reindex(totals.index)).abs()
    bad = gap[gap > (0.05 * totals).clip(lower=50)]
    if not bad.empty:
        raise ValueError(f"{table}: categories do not add up to the total for {len(bad)} cells, "
                         f"e.g. {bad.index[0]} off by {bad.iloc[0]:.0f}")


def parse(path: Path, table: str) -> pd.DataFrame:
    """Labelled SDMX CSV -> tidy table, one row per LGA x category combination."""
    cfg = TABLES[table]
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    raw.columns = [c.split(":")[0].strip() for c in raw.columns]  # 'REGION: Region' -> 'REGION'
    needed = {"DATAFLOW", "REGION", "OBS_VALUE", *FIXED, *cfg["dims"]}
    if missing := needed - set(raw.columns):
        raise ValueError(f"{table}: missing columns {sorted(missing)}")
    if set(raw["DATAFLOW"]) != {_expected_dataflow(table)}:
        raise ValueError(f"{table}: unexpected dataflow {sorted(set(raw['DATAFLOW']))}")
    for column, expected in FIXED.items():
        codes = set(raw[column].str.split(":").str[0].str.strip())
        if codes != {expected}:
            raise ValueError(f"{table}: expected {column}={expected} only, got {sorted(codes)}")

    out = pd.DataFrame()
    out["lga_code"], out["lga_name"] = _split(raw["REGION"])
    for dim, stem in cfg["dims"].items():
        out[f"{stem}_code"], out[stem] = _split(raw[dim])
    out[cfg["value"]] = pd.to_numeric(raw["OBS_VALUE"], errors="raise")

    if not out["lga_code"].str.fullmatch(r"2\d{4}").all():
        raise ValueError(f"{table}: non-Victorian region codes present")
    real = out.loc[~out["lga_code"].str.startswith("29"), "lga_code"].nunique()
    if real < MIN_LGAS:
        raise ValueError(f"{table}: only {real} Victorian LGAs, expected {MIN_LGAS}")
    keys = ["lga_code", *[f"{s}_code" for s in cfg["dims"].values()]]
    if out.duplicated(keys).any():
        raise ValueError(f"{table}: duplicate rows")
    if (out[cfg["value"]] < 0).any():
        raise ValueError(f"{table}: negative values")
    if cfg["totals"]:
        cells = out.groupby("lga_code").size()
        if cells.nunique() != 1:  # every LGA has every category combination
            raise ValueError(f"{table}: LGAs have different numbers of cells")
        _check_totals(out, table)
    return out.sort_values(keys).reset_index(drop=True)


# --------------------------------------------------------------------------- run
def run(force: bool = False, tables: list[str] | None = None) -> dict[str, pd.DataFrame]:
    results = {}
    for table in tables or list(TABLES):
        if table not in TABLES:
            raise KeyError(f"Unknown Census table {table}; known: {sorted(TABLES)}")
        print(f"  Census {table}")
        results[table] = common.run_source(
            partial(fetch, table), partial(parse, table=table),
            common.RAW_ROOT / f"census_{table.lower()}",
            common.LANDING_DIR / f"{TABLES[table]['output']}.parquet", force,
        )
    return results


if __name__ == "__main__":
    run()
