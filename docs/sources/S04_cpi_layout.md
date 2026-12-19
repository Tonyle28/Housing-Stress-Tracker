# S04 – ABS CPI, Melbourne, All groups: real API layout

Checked 2026-12-05. Extractor: `extractors/cpi.py`. Decision D6 (dataflow 2.0.0, base Sep 2025 = 100).

## Request
```
GET https://data.api.abs.gov.au/rest/data/ABS,CPI,2.0.0/1.10001.10.2.Q
Accept: application/vnd.sdmx.data+csv;version=1.0.0
```
No API key. Key `1.10001.10.2.Q` = measure 1, index 10001 (All groups CPI), TSEST 10 (Original),
region 2 (Melbourne), frequency Q. Adding `?startPeriod=2024-Q1` limits the range.
The monthly series is the same key with `.M` (not extracted yet).

## Response (CSV)
- Columns: `DATAFLOW, MEASURE, INDEX, TSEST, REGION, FREQ, TIME_PERIOD, OBS_VALUE, UNIT_MEASURE,
  OBS_STATUS, DECIMALS, OBS_COMMENT, BASE_PERIOD`.
- One series: 313 rows, `1948-Q3` to `2026-Q3`, no gaps. ~17 KB for the full history.
- Rows come back in **no guaranteed order**; sort by `TIME_PERIOD`.
- `TIME_PERIOD` is `YYYY-Qn` (quarterly) or `YYYY-MM` (monthly). `OBS_VALUE` is an index number.
- `BASE_PERIOD` is `25` for every row; `DATAFLOW` is `ABS:CPI(2.0.0)`.
- `OBS_STATUS`, `DECIMALS` and `OBS_COMMENT` are empty.

## Things to know
- **Base:** the monthly index is exactly 100.00 for Sep 2025 (confirmed). The quarterly index for
  2025-Q3 is 99.66, not 100, because a quarter is the average of its three months.
  So "Sep 2025 = 100" holds for the monthly series, not for the quarterly one.
- **Rebase:** ABS restates the whole history on a new base at once. The extractor always reloads the
  full series and rejects a file with more than one `BASE_PERIOD` or another dataflow version.
- **Freshness:** the quarterly series (to 2026-Q3) runs one quarter beyond the rent data (to Jun 2026).
  Monthly data already reaches Oct 2026 (104.37). Apr 2026 = 102.58, May 2026 = 101.63.
- **Join to rent:** both tables use the quarter-end date (`2026-06-30`), so the join is on `quarter`.
  Every rent quarter (Jun 1999 onward) has a CPI value.
- YoY check: 2026-Q3 vs 2025-Q3 is +3.59%.

## Tidy shape
`quarter (date, quarter end), cpi_index (float)`; grain: one row per quarter.
Output: `data/landing/s04_cpi_melbourne.parquet`.
