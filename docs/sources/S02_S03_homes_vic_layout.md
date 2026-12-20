# S02 and S03 – Homes Victoria Rental Report (suburb rents, affordable lettings): real file layout

Checked 2026-12-20 on the Jun 2026 files. Extractors: `extractors/suburb_rents.py` (S02),
`extractors/affordable.py` (S03); shared code in `extractors/homes_vic.py` (also used by S01).

## Where the files are
DataVic CKAN, one XLSX resource per quarter; each file is **cumulative** (Mar 2000 – Jun 2026,
106 quarters), so only the newest is downloaded (`homes_vic.latest_resource`). Resource URLs are
inconsistent (`...-december-quarter-2025-excel`, `...-and-town-june-quarter-2026`), so the quarter is
read from the resource name or URL.
- S03: dataset `rental-report-quarterly-affordable-rental-dwellings-by-lga` (~510 KB)
- S02: dataset `rental-report-quarterly-moving-annual-rents-by-suburb-and-town` (~1.2 MB)

## S03 – Affordable rental dwellings by LGA
- 5 sheets: `1 bedroom`, `2 bedroom`, `3 bedroom`, `4+ bedroom`, `All properties`.
- Row 1 title (plus a stray value `172` in FP1 on the 1 bedroom sheet, ignored); row 2 col A =
  dwelling type, B… = quarter repeated over 2 columns; row 3 = `Affordable`, `Percent`.
- **Col A = LGA** (no region column). 79 LGAs, same names as S01 (incl. `Mornington Penin'a`,
  `Merri-bek`), then `Table Total`, `Metro`, `Non-Metro`, `Table Total` (dropped).
- `Affordable` = number of new lettings affordable to a household on Centrelink income (rent ≤ 30%
  of gross income); `Percent` = their **share (0–1)** of all new lettings. No suppressed cells in Jun 2026.

## S02 – Moving annual median rent by suburb and town
- 7 sheets, same dwelling types as S01. Row 1 title + "Lease commenced in year ending"; rows 2–3
  quarter / `Count`,`Median` as S01.
- **Moving annual**: each quarter = median of new lettings in the 12 months ending that quarter.
  Smoother than S01's quarterly median; do not mix the two in one chart without saying so.
- Col A = Homes Victoria region (13: Inner Melbourne, Inner Eastern Melbourne, Southern Melbourne,
  Outer Western, North Western, North Eastern, Outer Eastern, South Eastern Melbourne, Mornington
  Peninsula, Geelong, Ballarat, Bendigo, Other Regional Centres), written on the first row only.
- Col B = **suburb group**, 146 of them, often several suburbs joined
  (`Bulleen-Templestowe-Doncaster`, `Albert Park-Middle Park-West St Kilda`); each region ends with
  `Group Total` (dropped). These are **not ABS suburbs (SAL) and do not nest in LGAs**: mapping them
  for Rent Finder is Phase 1.5 (seed table to ABS suburbs, S24).
- `-` = suppressed (few sales/lettings); 14 cells on All properties, ~2,500 on 1 bedroom flat.
