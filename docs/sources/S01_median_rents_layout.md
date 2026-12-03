# S01 – Homes Victoria "Quarterly median rents by LGA": real file layout

Checked 2026-12-03 on the Jun 2026 file (~690 KB).
Landing page: https://www.dffh.vic.gov.au/quarterly-median-rents-local-government-area-june-quarter-2026
(returns the XLSX directly, `Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`).

## Workbook
- 7 visible sheets, one per dwelling type: `1 bedroom flat`, `2 bedroom flat`, `3 bedroom flat`,
  `2 bedroom house`, `3 bedroom house`, `4 bedroom house`, `All properties`.
- Every sheet has the same shape: columns A–HL (220 columns), about 96 rows.
- The file is cumulative: **Jun 1999 to Jun 2026, 109 quarters**. One file is enough for full history.

## Sheet layout (wide)
| Row | Content |
|---|---|
| 1 | Title in A1 (merged A1:E1): "Quarterly median rents by Local Government Area" |
| 2 | A2 (merged A2:B2) = dwelling type; C2… = quarter label ("Jun 1999"), repeated over 2 columns |
| 3 | C3… alternates `Count`, `Median` (Count first); A3:B3 merged and empty |
| 4–90 | Data: col A = region (only on the first row of each region, otherwise empty), col B = LGA or `Group Total` |
| 91 | `Table Total` / `Victoria` |
| 92 | Blank |
| 93–95 | `METRO NON-METRO`: `Metro`, `Non-Metro`, `Victoria` |
| 96–97 | Blank (97 rows only on `3 bedroom flat`) |

Only 3 merged ranges per sheet (A1:E1, A2:B2, A3:B3), all in the header.

## Data rules
- 79 distinct LGAs (matches Victoria's 79 LGAs), grouped into 8 regions:
  Barwon South West, Grampians, Loddon Mallee, Hume, Gippsland,
  North and West Metro, Eastern Metro, Southern Metro.
- Region (col A) must be forward-filled. Drop rows where col B is `Group Total`, `Table Total`,
  `Metro`, `Non-Metro` or `Victoria` (the last appears twice) when building an LGA table.
- Missing or suppressed cells are the string `'-'` (19,214 cells), not blank. Store as NULL, never 0.
- All other cells are integers: Count = number of new lettings, Median = AU$ per week.
- Names are abbreviated or renamed: `Mornington Penin'a`, `Merri-bek` (formerly Moreland).
  The LGA-name crosswalk must handle these. `Hume` is both a region (col A) and an LGA (col B).

## Target tidy shape
`region, lga, dwelling_type, quarter_end_date, lettings_count, median_rent_weekly`
(grain: LGA × dwelling type × quarter). ~79 × 7 × 109 rows before dropping `'-'`.

## Open points
- Confirm whether older quarters are revised between releases (full reload per release is planned anyway).
- Check an older file (e.g. Mar 2024) to see if headers or sheet names ever differ.
