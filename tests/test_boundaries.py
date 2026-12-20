"""LGA boundaries (S10/S11) parser tests on SYNTHETIC GeoJSON bundles (real ABS field names)."""

import json

import pytest

from extractors import boundaries

CODES = [f"2{i:03d}0" for i in range(1, 80)]


def _square(lon, lat, d=0.1):
    return {"type": "Polygon", "coordinates": [[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]}


def _bundle(tmp_path, point_lat=-37.5, drop_polygon=False):
    polys, points = [], []
    for n, c in enumerate(CODES):
        geom = None if (drop_polygon and n == 0) else _square(144 + n * 0.01, -37.6)
        polys.append({"type": "Feature", "geometry": geom,
                      "properties": {"LGA_CODE_2026": c, "LGA_NAME_2026": f"Synthetic {n}", "AREA_ALBERS_SQKM": 100.0}})
        points.append({"type": "Feature", "geometry": {"type": "MultiPoint", "coordinates": [[144.05 + n * 0.01, point_lat]]},
                       "properties": {"LGA_CODE_2026": c}})
    polys.append({"type": "Feature", "geometry": None,  # special area: no shape, like the real service
                  "properties": {"LGA_CODE_2026": "29499", "LGA_NAME_2026": "No usual address (Vic)", "AREA_ALBERS_SQKM": 0}})
    path = tmp_path / "bundle.json"
    path.write_text(json.dumps({"polygons": {"type": "FeatureCollection", "features": polys},
                                "points": {"type": "FeatureCollection", "features": points}}))
    return path


def test_parse_2026_with_centre_points(tmp_path):
    df = boundaries.parse(_bundle(tmp_path), "LGA2026")
    assert list(df.columns) == ["lga_code", "lga_name", "area_sqkm", "centre_lon", "centre_lat"]
    assert len(df) == 80
    real = df[~df.lga_code.str.startswith("29")]
    assert real.centre_lat.eq(-37.5).all()


def test_geojson_keeps_real_lgas_only(tmp_path):
    out = tmp_path / "lga.geojson"
    boundaries.write_geojson(_bundle(tmp_path), "LGA2026", out)
    fc = json.loads(out.read_text())
    assert len(fc["features"]) == 79
    assert set(fc["features"][0]["properties"]) == {"lga_code", "lga_name"}


def test_rejects_missing_polygon_and_point_outside_victoria(tmp_path):
    with pytest.raises(ValueError, match="no polygon"):
        boundaries.parse(_bundle(tmp_path, drop_polygon=True), "LGA2026")
    with pytest.raises(ValueError, match="outside Victoria"):
        boundaries.parse(_bundle(tmp_path, point_lat=-30.0), "LGA2026")


def test_parse_2021_attributes_only(tmp_path):
    feats = [{"type": "Feature", "geometry": None,
              "properties": {"lga_code_2021": c, "lga_name_2021": f"S{n}", "area_albers_sqkm": 50.0}}
             for n, c in enumerate(CODES)]
    path = tmp_path / "b21.json"
    path.write_text(json.dumps({"polygons": {"type": "FeatureCollection", "features": feats}}))
    df = boundaries.parse(path, "LGA2021")
    assert list(df.columns) == ["lga_code", "lga_name", "area_sqkm"] and len(df) == 79
