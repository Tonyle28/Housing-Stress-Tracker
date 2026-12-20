# S05 / S06 – ABS Census 2021 by LGA (Victoria): real API layout

Checked 2026-12-20. Extractor: `extractors/census.py` (one module, tables listed per source in
`sources.yml`: S05 = G02, S06 = G33, G37, G40).

## Request
```
GET https://data.api.abs.gov.au/rest/data/ABS,C21_G02_LGA,1.0.0/..LGA2021.2
Accept: application/vnd.sdmx.data+csv;version=1.0.0;labels=both
```
Same for `C21_G33_LGA`, `C21_G37_LGA`, `C21_G40_LGA` with key `...LGA2021.2` (one more dimension).
The last two key parts are `REGION_TYPE = LGA2021` and `STATE = 2` (Victoria); `LGA` alone returns
`NoRecordsFound`. `labels=both` writes every code as `code: label`, so no codelist call is needed.

| Table | Dimensions (besides REGION) | Victorian rows | Value |
|---|---|---|---|
| G02 Selected medians and averages | MEDAVG (8 measures) | 650 | median / average |
| G33 Household income (weekly) by household composition | HIND (20 bands incl. `_T`, `18` partial, `_N` not stated) × HHCD (`_T`, family, non-family) | 4,860 | households |
| G37 Tenure and landlord type by dwelling structure | TENLLD (12, incl. `_T` and subtotal `R_T` = all rented) × STRD (6) | 5,832 | dwellings |
| G40 Rent (weekly) by landlord type | RNTRD (16 bands incl. `_T`, `_N`) × LLDD (7) | 9,072 | renting households |

G02 measures: 1 median age, 2 personal income $/wk, 3 family income $/wk, **4 household income
$/wk**, **5 mortgage $/month**, **6 rent $/wk**, 7 persons per bedroom, 8 household size.

## Regions
- 81 Victorian regions: **79 real LGAs** plus special areas with codes `29xxx` (Unincorporated Vic,
  Migratory - Offshore - Shipping). Staging drops `29xxx`. G02 has a few medians missing for them.
- ABS 2021 names differ from the rent data: `Moreland` (renamed **Merri-bek** in Sept 2022),
  `Colac Otway` (rent: `Colac-Otway`), and a ` (Vic.)` suffix on Bayside, Kingston, Latrobe.
  The dbt macro `harmonise_lga_name` maps them; test `assert_census_lgas_match_rent` checks 79 ↔ 79.
  The full 2021 ↔ 2026 boundary crosswalk is for `dim_lga` (D7, S10–S11).

## Things to know
- **One point in time:** Census night, 10 August 2021. Never mix 2021 incomes with 2026 rents
  directly; uplift incomes in the affordability mart (by WPI, S08) and label the result an estimate.
  Census 2026 results are expected from mid/late 2027.
- **Perturbation:** the ABS randomly adjusts cells for privacy, so categories do not add up
  exactly to totals. The extractor only stops on gaps above max(50, 5%) of the total.
- Labels contain commas (`$1,000-$1,249`, `Semi-detached, row or terrace house, townhouse etc.`)
  and are quoted in the CSV.
- G02 `median_rent_weekly` covers **all** renting households in 2021, not new lettings like S01,
  so it is lower than the S01 median for the same quarter. Do not compare them as like for like.
- Data never changes, so after the first download every run is a no-op.
