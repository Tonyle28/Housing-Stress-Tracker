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
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m extractors.rent      # S01: Homes Victoria median rents by LGA
pytest -q
```

## Current state (update every session)
- Phase 0 in progress. S01 extractor works on real data.
- Next: S04 CPI extractor → dbt + DuckDB (`stg_rent`, `stg_cpi`, `fct_real_rent_lga` + tests)
  → `extractors/sources.yml` → GitHub Actions pipeline workflow (every 3 weeks).
- Planned later (do not start before Phase 0 is stable): pluggable forecast models (Phase 1),
  Rent Finder v1 in the browser (Phase 1.5), RAG + agent on the OCI VM (Phase 2–3).
- Listing sites (realestate.com.au, Domain): search links only, never scrape (D12).
- As of 2026-12-03, local `main` is 1 commit ahead of `origin/main` (not pushed).

## Work log (newest first; keep ~15 entries, fold older ones into one summary line)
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
