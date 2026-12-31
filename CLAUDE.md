# CLAUDE.md — shared context for Claude (chat and Claude Code)

Read this first in every session. Keep it short: details live in `PLAN.md`.

## Project
Melbourne Housing Stress Tracker: a portfolio data engineering + AI project by Tony
(data science student at Swinburne, works as a data engineer). It answers: where in
Melbourne is rent pressure building, how fast, and what can renters do about it.

## Where things are
- `PLAN.md`: scope, architecture (§3), status (§13), decision log (§15). Source of truth for decisions.
- `docs/sources/`: one note per source with the real file layout.
- `extractors/` (one module per source), `dbt/`, `orchestration/`, `tests/`.
- Source tracking sheet (23 sources, glossary, check list):
  https://docs.google.com/spreadsheets/d/1ZGgCRX3-bCTxzkdmCitSIKJrb-VMCdv-Kt4V9xDSiCM/edit
- UI design canvas (Overview + Ask pages): https://claude.ai/artifact/DTZJNwk9gzv42JFAitr6Cb
- Older spec doc (PLAN.md wins on any conflict): https://claude.ai/artifact/NGEfW5yDAJah1HpBM9Ljii

## Rules for every session
1. Before working: read this file, then `PLAN.md` §13 (status) and §15 (decisions).
2. Brief the approach before writing code, and wait for Tony's OK on non-trivial changes.
3. After finishing a task: add an entry to the work log below (newest first), update
   "Current state", and tick `PLAN.md` §13. If an architectural decision changes, add a
   row to `PLAN.md` §15 instead of changing the design silently.
4. Reply to Tony in Vietnamese. Code, comments, commit messages and docs in English.
5. Follow `PLAN.md` §12 conventions. Never commit secrets or anything under `data/`.
   Synthetic data must be labelled SYNTHETIC.
6. Never run `git commit` or `git push`: Tony commits and pushes himself. Leave changes
   uncommitted and list the changed files at the end. Ask before deleting files or
   touching cloud resources.

## How to run
```bash
python3.13 -m venv .venv && source .venv/bin/activate   # Python pinned in .python-version
pip install -r requirements.txt
python -m extractors.run       # all active sources (--only S04, --force)
pytest -q
dbt build --project-dir dbt --profiles-dir dbt   # run from the repo root; DuckDB file in data/warehouse/
```

## Current state (update every session)
- Phase 0 sources done: S01 rent, S04 CPI, S08 WPI, S12 VHR (snapshots), S05–S06 Census 2021,
  S09 SEIFA, S10–S11 LGA boundaries all run on real data. S02 suburb rents and S03 affordable
  lettings ran on real data too (all 10 Phase 0 sources). Last `dbt build` (12-28): 102 ok, 1 known warn.
- dbt on DuckDB: 13 staging models, marts `fct_real_rent_lga` (D15) and `dim_lga` (D17, the LGA key
  table).
- Extractors share `extractors/common.py` (+ `homes_vic.py` for S01–S03); registry `extractors/sources.yml`.
- GitHub Actions written (D18): `pipeline.yml` every 3 weeks + manual, `ci.yml` on push; state in the
  `pipeline-state` release via `scripts/state.sh` (runbook `docs/ops/pipeline.md`). Pending: seed the
  state from the Mac, first manual run.
- Next (D16): JSON export -> React dashboard. `fct_affordability_lga` is Phase 1.
- Planned later (do not start before Phase 0 is stable): pluggable forecast models (Phase 1),
  Rent Finder v1 in the browser (Phase 1.5), RAG + agent on the OCI VM (Phase 2–3).
- Listing sites (realestate.com.au, Domain): search links only, never scrape (D12).

## Work log (newest first; keep ~15 entries, fold older ones into one summary line)
- 2026-12-30 · chat · First CI run failed: plain `pytest` on the runner could not import `extractors`
  (collection errors). Added `pytest.ini` (`pythonpath = .`, `testpaths = tests`); bumped actions to
  checkout@v5 / setup-python@v6 (Node 20 deprecation warning). Reproduced and verified on a clean
  checkout: 41 passed, dbt parse OK. Not committed.
- 2026-12-30 · chat · GitHub Actions: `.github/workflows/pipeline.yml` (gate job: weekly cron, runs every
  3rd ISO week; restore state -> extractors -> dbt build -> save state -> summary; a failing source or
  dbt marks the run failed only at the end), `ci.yml` (pytest + dbt parse). `scripts/state.sh`
  (download/unpack/pack/upload to release `pipeline-state`, 6 dated backups, refuses an upload with
  fewer VHR snapshots than restored), `scripts/run_summary.py`, runbook `docs/ops/pipeline.md`, D18
  (no Dagster yet). Tested locally: pack 3.4 MB, guard works with a fake gh, dbt parse OK. Not committed.
- 2026-12-28 · chat · Live run 12-20: S02 OK; S03 failed on a header typo `Dec2013` (no space). Quarter
  parser in `homes_vic.py` now allows an optional space (+1 test assertion); the real S03 file parses:
  41,870 rows = 79 LGAs x 5 types x 106 quarters, no suppressed cells. Not committed.
- 2026-12-20 · chat · S03 affordable lettings by LGA (`extractors/affordable.py`) and S02 moving annual
  rent by suburb group (`extractors/suburb_rents.py`); shared `extractors/homes_vic.py` (latest CKAN XLSX
  + wide-sheet parser) now also used by S01 - re-parsed Tony's real S01 file: output identical
  (60,277 rows, assert_frame_equal). Staging `stg_affordable_lettings`, `stg_suburb_rents`, grain/
  suppression test; S03 LGAs added to the dim_lga coverage test. 5 new pytest (41 total); `dbt build`
  102 pass + 1 known warn with SYNTHETIC S02/S03 values in a sandbox copy. Layouts checked by opening the
  real Jun 2026 files in the browser. Not committed.
- 2026-12-20 · chat · S09–S11: `extractors/seifa.py` (ABS_SEIFA2021_LGA 1.1.0, whole country, keep Vic),
  `extractors/boundaries.py` (ABS ArcGIS map service: LGA 2021 attributes; LGA 2026 simplified GeoJSON
  ~160 KB + label points as centres). Staging `stg_seifa`, `stg_lga_2021`, `stg_lga_2026`; seed
  `lga_code_changes_2021_2026` (Moreland 25250 -> Merri-bek 24700, the only Vic change); mart `dim_lga`
  (79 rows, region from rent data) + 2 tests (every source finds its LGA; changed code keeps area).
  Decision D17. 6 new pytest (36 total); `dbt build` 91 pass + 1 known warn on SYNTHETIC S09–S11 values
  with real codes/names in a sandbox copy. Map-service queries replayed in the browser. Not committed.
- 2026-12-20 · chat · S05–S06 Census 2021 by LGA: `extractors/census.py` (ABS API `C21_G02/G33/G37/G40_LGA`,
  key `..LGA2021.2`, labelled CSV; checks totals allowing for ABS perturbation), `run.py` passes
  `tables` from `sources.yml`, `abs_csv(labels=True)`. Staging `stg_census_medians` (wide),
  `_household_income`, `_tenure`, `_rent` + macro `harmonise_lga_name` (Moreland -> Merri-bek,
  Colac Otway -> Colac-Otway, drop ' (Vic.)'). 4 pytest (30 total), `dbt build` 66 pass + 1 known warn
  on SYNTHETIC Census values in a sandbox copy; Tony's real S12 (515 rows) and S08 (117) verified.
  Not committed.
- 2026-12-20 · chat · S08 WPI: `extractors/wpi.py` (ABS,WPI,1.2.0, key 1.THRPEB.7.TOT.10.2.Q,
  Original only: no SA series for states; base 2008-09 = 100, rebase check), 3 pytest (26 total pass),
  `stg_wpi` + consecutive-quarter test. Moved the ABS 'YYYY-Qn' date helper into `common.py`.
  Series checked in the browser (117 quarters, 1997-Q3 to 2026-Q3); chat's sandbox can't reach the
  ABS API, so no real Parquet yet. Not committed.
- 2026-12-19 · chat · S12 VHR: `extractors/vhr.py` (20 HTML tables -> tidy rows; snapshot kept only
  when the numbers change; landing rebuilt from all snapshots), real-page fixture + 8 pytest (23 total
  pass), `stg_vhr` + 3 singular tests (`dbt build` 42 pass, 1 expected warn: the source's own 27-row
  slip in transfer bedrooms Jun-26). Added `beautifulsoup4`. Layout in `docs/sources/S12_vhr_layout.md`.
  Chat's sandbox cannot reach homes.vic.gov.au, so no live snapshot yet. Not committed.
- 2026-12-09 · Claude Code · Added `extractors/common.py` (connections, raw files, manifest, Parquet),
  `sources.yml` and `run.py`; `rent.py` / `cpi.py` keep only source-specific code. Fixed two bugs:
  duplicate raw copies on a later day, and stale Parquet after a failed parse. 15 pytest pass, Parquet
  identical to before, `dbt build` 29/29. Build order changed (D16). Not committed.
- 2026-12-09 · Claude Code · Mart `fct_real_rent_lga` (real rent, nominal/real YoY; Tony approved D15),
  1 dbt unit test (SYNTHETIC rows) + 3 singular tests; `dbt build` 29/29. Cross-checked all 60,277 rows
  against a pandas recompute (max diff 0.005, rounding). Added `scripts/export_for_review.py` on 12-05.
  Not committed.
- 2026-12-05 · Claude Code · dbt staging: `dbt/` project (dbt-core 1.12, dbt-duckdb 1.11 on Python 3.13),
  views `stg_rent` (trim, 'Mornington Penin'a' -> 'Mornington Peninsula', bedrooms, property_type) and
  `stg_cpi`; 2 generic + 5 singular tests plus column tests, 17 checks pass. Added dbt deps to
  `requirements.txt`, `dbt/.user.yml` to `.gitignore`. Not committed.
- 2026-12-05 · Claude Code · Wrote `extractors/cpi.py` (S04, ABS CPI Melbourne quarterly, SDMX CSV)
  and `tests/test_cpi.py`; layout in `docs/sources/S04_cpi_layout.md`. Real run: 313 quarters
  (1948-Q3 to 2026-Q3), covers every rent quarter. Note: quarterly 2025-Q3 = 99.66; only the
  monthly Sep 2025 is exactly 100. Not committed.
- 2026-12-03 · chat · Fixed plan inconsistencies found by Claude Code: Census moved to Phase 1;
  agent has 4 tools; state store = GitHub Release asset in Phase 0–1, OCI from Phase 2 (D13);
  Python pinned to 3.13 (`.python-version`, needs dbt-core ≥ 1.11); `rent_finder_suburbs` row
  moved into the marts table; Forecast page gets a "Compare models" panel (D14). Not committed.
- 2026-12-03 · chat · Added decisions D8–D12 to `PLAN.md`: run every 3 weeks; model-agnostic
  forecasting with backtest selection; Rent Finder (budget, bedrooms, workplace → ranked suburbs
  + 4-quarter forecast, filter + transparent score, v1 in browser); VM pulls from Object Storage;
  listing sites via search links only. New sources S24–S27. Roadmap now ~13 weeks.
- 2026-12-03 · chat · Architecture review. Recorded decisions D1–D7 in `PLAN.md` §15
  (pipeline on GitHub Actions, DuckDB first and Postgres only for the agent, `sources.yml`
  registry, `dim_lga` crosswalk). Updated `PLAN.md` §2–4, 7–14. Created this file.
- 2026-12-03 · Claude Code · Created folder structure and `.gitignore`. Opened the S01 XLSX
  (layout in `docs/sources/S01_median_rents_layout.md`). Wrote `extractors/rent.py` and 5 tests.
  Real run: 60,277 rows, 79 LGAs, 109 quarters (Jun 1999–Jun 2026). Commit f9b2305.
- 2026-12-01 · chat · Chose the topic. Created `PLAN.md`, the UI design, source research
  (23 sources) and the tracking sheet. Built a synthetic-data skeleton outside the repo
  (`housing-stress-tracker.zip`: dbt models + tests, Dagster, storage helper) to port from.
