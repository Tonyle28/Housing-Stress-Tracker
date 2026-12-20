# S09 SEIFA 2021 and S10–S11 LGA boundaries (Victoria): real API layout

Checked 2026-12-20. Extractors: `extractors/seifa.py`, `extractors/boundaries.py`. Mart: `dim_lga`.

## S09 – SEIFA 2021 by LGA
```
GET https://data.api.abs.gov.au/rest/data/ABS,ABS_SEIFA2021_LGA,1.1.0/all
Accept: application/vnd.sdmx.data+csv;version=1.0.0;labels=both
```
- Dimensions: `LGA_2021`, `SEIFAINDEXTYPE`, `SEIFA_MEASURE`; **no state dimension**, so the whole
  country comes back (24,860 rows) and the parser keeps codes `2xxxx`.
- Indexes: **IRSD** (disadvantage; main one here), IRSAD, IER (economic resources), IEO (education
  and occupation). Measures include `SCORE`, `RWSD` (decile within state), `RWSR` (rank within state),
  `RWAD` (decile within Australia), `URP` (usual resident population), `MINS`/`MAXS` (SA1 range).
- Lower IRSD score / decile 1 = more disadvantaged. One point in time (Census 2021).

## S10–S11 – LGA boundaries (ABS ArcGIS map service)
```
GET https://geo.abs.gov.au/arcgis/rest/services/ASGS{2021|2026}/LGA/MapServer/{layer}/query
    ?where=STATE_CODE_2026='2'&outFields=...&returnGeometry=true&outSR=4326&f=geojson
    &maxAllowableOffset=0.005&geometryPrecision=4
```
- Layers: `0` LGA (full detail), `1` LGA_GEN (generalised, but ~9 MB for Victoria: not used),
  `2` LGA_PT (one label point per LGA, MultiPoint). Field names are lower case in 2021
  (`lga_code_2021`) and upper case in 2026 (`LGA_CODE_2026`).
- Layer 0 simplified with `maxAllowableOffset=0.005` (~500 m) gives **~160 KB** of GeoJSON for
  Victoria: enough for an LGA choropleth, not for exact distances. Distances use the label point.
- 82 features each year: 79 real LGAs + special areas `29xxx` (no shape, no point).
- Written to `data/landing/s11_lga_2026_vic.geojson` (real LGAs, properties `lga_code`, `lga_name`)
  and `s11_lga_2026_vic.parquet` (code, name, area, centre lon/lat). 2021: attributes only.
- Fallback if the service changes: ABS digital boundary files (ASGS Edition 3, LGA 2021 / 2026
  GeoPackage or shapefile ZIP) on abs.gov.au; simplify with mapshaper before use.

## 2021 → 2026 in Victoria (checked)
All 79 LGAs keep code, boundary and area except **Moreland 25250 → Merri-bek 24700** (renamed
26 Sep 2022, same area). Names also change suffix `(Vic.)` → `(Vic)` for Bayside, Kingston,
Latrobe. Recorded in dbt seed `lga_code_changes_2021_2026.csv`; `dim_lga` applies it, and test
`assert_dim_lga_code_changes_keep_area` checks a changed code keeps its area.
