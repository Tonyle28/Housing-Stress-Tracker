"""S10/S11 extractor: ABS LGA boundaries for Victoria (ASGS 2021 and 2026 editions).

Layout notes: docs/sources/S09_S11_seifa_boundaries_layout.md

Source: the ABS ArcGIS map service (geo.abs.gov.au), which returns GeoJSON directly, so no
shapefile ZIP and no GIS library are needed.
    LGA2021 (S10): attributes only (code, name, area). Census and SEIFA use 2021 codes.
    LGA2026 (S11): boundaries simplified to ~500 m (about 155 KB for Victoria) for the dashboard
                   map, plus the ABS label point of each LGA (used as its centre for distances).

Run:  python -m extractors.boundaries            (both)
      python -m extractors.run --only S11

In Victoria the only change 2021 -> 2026 is Moreland (25250) -> Merri-bek (24700), same area;
dbt seed `lga_code_changes_2021_2026` records it and dim_lga applies it.
"""

from __future__ import annotations

import json
from functools import partial
from pathlib import Path

import pandas as pd

from extractors import common

SERVICE = "https://geo.abs.gov.au/arcgis/rest/services/ASGS{year}/LGA/MapServer"
EDITIONS: dict[str, dict] = {
    "LGA2021": {"year": "2021", "fields": "lower", "geometry": False, "output": "s10_lga_2021_vic"},
    "LGA2026": {"year": "2026", "fields": "upper", "geometry": True, "output": "s11_lga_2026_vic"},
}
SIMPLIFY_DEGREES = 0.005  # ~500 m; fine for an LGA choropleth, not for exact distances
VIC_BBOX = (140.9, -39.3, 150.1, -33.9)  # lon_min, lat_min, lon_max, lat_max
MIN_LGAS = 79


def _field(edition: str, name: str) -> str:
    year = EDITIONS[edition]["year"]
    f = f"{name}_{year}"
    return f.upper() if EDITIONS[edition]["fields"] == "upper" else f.lower()


def _query(edition: str, layer: int, out_fields: list[str], geometry: bool, **extra) -> dict:
    cfg = EDITIONS[edition]
    params = {
        "where": f"{_field(edition, 'state_code')}='2'",
        "outFields": ",".join(out_fields),
        "returnGeometry": str(geometry).lower(),
        "outSR": "4326",
        "f": "geojson",
        **extra,
    }
    data = json.loads(common.http_get(f"{SERVICE.format(year=cfg['year'])}/{layer}/query", params=params))
    if data.get("exceededTransferLimit"):
        raise RuntimeError(f"{edition}: the map service cut the result short")
    if "features" not in data:
        raise RuntimeError(f"{edition}: unexpected map service answer: {str(data)[:200]}")
    return data


# --------------------------------------------------------------------------- fetch
def fetch(edition: str) -> tuple[Path, bool]:
    code, name, area = _field(edition, "lga_code"), _field(edition, "lga_name"), "area_albers_sqkm"
    area = area.upper() if EDITIONS[edition]["fields"] == "upper" else area
    bundle = {"polygons": _query(edition, 0, [code, name, area], EDITIONS[edition]["geometry"],
                                 maxAllowableOffset=str(SIMPLIFY_DEGREES), geometryPrecision="4")}
    if EDITIONS[edition]["geometry"]:
        bundle["points"] = _query(edition, 2, [code], True, geometryPrecision="5")
    content = json.dumps(bundle, sort_keys=True).encode()
    url = SERVICE.format(year=EDITIONS[edition]["year"])
    return common.save_raw(common.RAW_ROOT / edition.lower(), content, f"{edition.lower()}_vic", ".json",
                           {"source_url": url, "simplify_degrees": SIMPLIFY_DEGREES})


# --------------------------------------------------------------------------- parse
def _in_vic(lon: float, lat: float) -> bool:
    return VIC_BBOX[0] <= lon <= VIC_BBOX[2] and VIC_BBOX[1] <= lat <= VIC_BBOX[3]


def parse(path: Path, edition: str) -> pd.DataFrame:
    """Bundle -> one row per Victorian region: code, name, area, and (2026) centre point."""
    bundle = json.loads(path.read_text())
    code, name = _field(edition, "lga_code"), _field(edition, "lga_name")
    area = "AREA_ALBERS_SQKM" if EDITIONS[edition]["fields"] == "upper" else "area_albers_sqkm"
    rows = [f["properties"] for f in bundle["polygons"]["features"]]
    out = pd.DataFrame({
        "lga_code": [str(r[code]) for r in rows],
        "lga_name": [r[name] for r in rows],
        "area_sqkm": pd.to_numeric([r[area] for r in rows]),
    })
    real = ~out["lga_code"].str.startswith("29")
    if not out["lga_code"].str.fullmatch(r"2\d{4}").all():
        raise ValueError(f"{edition}: non-Victorian codes")
    if out["lga_code"].duplicated().any():
        raise ValueError(f"{edition}: duplicate LGA codes")
    if real.sum() < MIN_LGAS:
        raise ValueError(f"{edition}: only {real.sum()} Victorian LGAs, expected {MIN_LGAS}")

    if EDITIONS[edition]["geometry"]:
        shapes = {str(f["properties"][code]): f["geometry"] for f in bundle["polygons"]["features"]}
        for c in out.loc[real, "lga_code"]:
            g = shapes.get(c)
            if not g or g["type"] not in {"Polygon", "MultiPolygon"}:
                raise ValueError(f"{edition}: LGA {c} has no polygon")
        points = {}
        for f in bundle["points"]["features"]:
            coords = f["geometry"]["coordinates"] if f.get("geometry") else []
            if coords:
                lon, lat = coords[0] if f["geometry"]["type"] == "MultiPoint" else coords
                points[str(f["properties"][code])] = (lon, lat)
        out["centre_lon"] = out["lga_code"].map(lambda c: points.get(c, (None, None))[0])
        out["centre_lat"] = out["lga_code"].map(lambda c: points.get(c, (None, None))[1])
        bad = out[real & ~out.apply(lambda r: r.centre_lon is not None and _in_vic(r.centre_lon, r.centre_lat), axis=1)]
        if not bad.empty:
            raise ValueError(f"{edition}: centre points missing or outside Victoria: {bad.lga_code.tolist()}")
    return out.sort_values("lga_code").reset_index(drop=True)


def write_geojson(path: Path, edition: str, target: Path) -> None:
    """Real LGAs only, with code and name, for the dashboard map."""
    bundle = json.loads(path.read_text())
    code, name = _field(edition, "lga_code"), _field(edition, "lga_name")
    features = [
        {"type": "Feature", "geometry": f["geometry"],
         "properties": {"lga_code": str(f["properties"][code]), "lga_name": f["properties"][name]}}
        for f in bundle["polygons"]["features"]
        if f.get("geometry") and not str(f["properties"][code]).startswith("29")
    ]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"type": "FeatureCollection", "features": features}, separators=(",", ":")))


# --------------------------------------------------------------------------- run
def run(force: bool = False, tables: list[str] | None = None) -> dict[str, pd.DataFrame]:
    results = {}
    for edition in tables or list(EDITIONS):
        if edition not in EDITIONS:
            raise KeyError(f"Unknown edition {edition}; known: {sorted(EDITIONS)}")
        print(f"  {edition}")
        raw_dir = common.RAW_ROOT / edition.lower()
        output = common.LANDING_DIR / f"{EDITIONS[edition]['output']}.parquet"
        results[edition] = common.run_source(partial(fetch, edition), partial(parse, edition=edition),
                                             raw_dir, output, force)
        if EDITIONS[edition]["geometry"]:
            raw = raw_dir / common.read_manifest(raw_dir)["file"]
            write_geojson(raw, edition, output.with_suffix(".geojson"))
    return results


if __name__ == "__main__":
    run()
