# S12 – Victorian Housing Register (VHR) applications: real page layout

Checked 2026-12-19 (page shows Sep-25 to Sep-26). Extractor: `extractors/vhr.py`.
Fixture: `tests/fixtures/s12_vhr_page.html` (real content, markup stripped).

## Request
```
GET https://www.homes.vic.gov.au/applications-victorian-housing-register-vhr
User-Agent: housing-stress-tracker/0.1 (personal portfolio project)
```
HTML only, no API or download for these tables. `robots.txt` (standard Drupal) does not disallow
this page. Run every 3 weeks at most (D8); one request per run.

## What the page holds
- **20 tables**, Victoria-wide only (no LGA or area split). Each table has columns for the
  **last 5 quarters only** (`Sep-25 … Sep-26`), first header cell empty.
- Each table sits under an `<h3>` written `<topic> — <scope>`; the dash may be `—`, `–` or `-`.

| Topic (`table_id`) | new / all | new / priority_access | new / register_of_interest | transfer / all |
|---|---|---|---|---|
| Applications by type (`application_type`) | ✓ | | | ✓ |
| VHR category (`vhr_category`) | ✓ | | | ✓ |
| Family violence (`family_violence`) | ✓ | | | ✓ |
| Aboriginal households (`aboriginal`) | ✓ | ✓ | ✓ | ✓ |
| Household type (`household_type`) | ✓ | ✓ | ✓ | ✓ |
| Number of bedrooms (`bedrooms`) | ✓ | ✓ | ✓ | ✓ |
| Preferred provider (`preferred_provider`) | ✓ | | | ✓ |

- `new` = people not in social housing yet; `transfer` = current tenants asking to move.
- Every table ends with a `Total` row. Totals agree across tables of the same group/subset, except
  family violence, which counts only applications approved for that reason.
- A separate XLSX (location preferences by "broadband" area) is linked on the page; not extracted yet.
  Its counts can exceed the number of applications (up to 5 areas per application).

## Things to know
- **Only 5 quarters are shown**, so history exists only if we keep snapshots. The extractor keeps the
  HTML whenever the parsed numbers change, and rebuilds `data/landing/s12_vhr.parquet` from all
  snapshots (`snapshot_at` column). `stg_vhr` takes the latest snapshot per quarter.
  **The snapshots in `data/raw/s12_vhr/` must survive between GitHub Actions runs** (Release asset,
  D13); losing them loses history that the source no longer publishes.
- **Revisions:** the page says regular quality checks may slightly change published figures.
- **`<5`** means 0–4 (confidentiality). Stored as NULL with `is_suppressed = true`, never 0.
- **Cells carry `&nbsp;`**, and one label is three `<strong>` words joined by `&nbsp;`
  (`Register of interest`); text is whitespace-normalised.
- **Source typos handled:** `3.558` (transfer household type, Single parent, Jun-26) means 3,558
  (the total only adds up that way); `Singles general` in one table means `Single general`.
- **Source slip kept as published:** transfer bedrooms, Jun-26: rows sum to 10,923 but Total is 10,950.
  The extractor warns for gaps up to 1% of the total and stops on larger gaps; dbt test
  `assert_stg_vhr_totals` is a warning for the same reason.
- No "last updated" date on the page; `snapshot_at` is the download time (UTC).

## Checkpoint (Sep-26)
New applications 57,604 (Priority 32,947 + Register of interest 24,657); transfer applications 11,305.
