# S08 – ABS Wage Price Index, Victoria: real API layout

Checked 2026-12-20. Extractor: `extractors/wpi.py`.

## Request
```
GET https://data.api.abs.gov.au/rest/data/ABS,WPI,1.2.0/1.THRPEB.7.TOT.10.2.Q
Accept: application/vnd.sdmx.data+csv;version=1.0.0
```
No API key. Dataflow `WPI` version 1.2.0 (data structure 1.2.0). Key dimensions in order:

| Dimension | Code | Meaning |
|---|---|---|
| MEASURE | 1 | Quarterly index (2 = % change q/q, 3 = % change y/y) |
| INDEX | THRPEB | Total hourly rates of pay excluding bonuses (the headline WPI) |
| SECTOR | 7 | Private and public |
| INDUSTRY | TOT | All industries |
| TSEST | 10 | Original |
| REGION | 2 | Victoria |
| FREQ | Q | Quarterly |

## Response (CSV)
- Columns: `DATAFLOW, MEASURE, INDEX, SECTOR, INDUSTRY, TSEST, REGION, FREQ, TIME_PERIOD, OBS_VALUE,
  UNIT_MEASURE, BASE_PERIOD, OBS_STATUS, OBS_COMMENT`. Lines end in CRLF.
- 117 rows, `1997-Q3` to `2026-Q3`, no gaps, sorted. `DATAFLOW` is `ABS:WPI(1.2.0)`.
- `BASE_PERIOD`, `OBS_STATUS` and `OBS_COMMENT` are empty (unlike CPI, which fills BASE_PERIOD).

## Things to know
- **No seasonally adjusted series for states**: key `…20.2.Q` returns `NoRecordsFound`. Use Original
  and compare a quarter with the same quarter a year earlier.
- **Base:** financial year 2008-09 = 100. The four quarters 2008-Q3..2009-Q2 (98.7, 99.8, 100.5,
  101.0) average exactly 100. The extractor stops if that average drifts (a rebase).
- Latest: 2026-Q3 = 163.9, up 3.3% on 2025-Q3 (158.7).
- WPI measures the price of a fixed basket of jobs, not average earnings; it suits "have wages kept
  up with rents" but not household income levels (that comes from the Census, S05–S06).
