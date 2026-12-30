# Running the pipeline (GitHub Actions)

Two workflows in `.github/workflows/`:

| Workflow | When | What |
|---|---|---|
| `pipeline.yml` | Cron every Monday ~06:17 Melbourne, runs every 3rd ISO week (D8); or **Actions → pipeline → Run workflow** | restore state → `python -m extractors.run` → `dbt build` → save state → summary |
| `ci.yml` | Every push / pull request | `pytest -q` and `dbt parse` (no data, no network) |

## State between runs (D13)
Every runner starts empty, but the VHR page only shows 5 quarters, so its snapshots must survive.
`scripts/state.sh` packs `data/raw` (files, manifests, VHR snapshots) and `data/landing` into
`state.tar.gz` (~3.5 MB) and keeps it in the GitHub Release **`pipeline-state`**, plus the 6 newest
dated copies (`state-YYYYMMDDTHHMMSSZ.tar.gz`) as backups. The DuckDB file is rebuilt by dbt.

Safety: the upload refuses to run if the new state has fewer VHR snapshots than the one restored.
A source that fails does not stop the others, dbt or the state upload; the run is marked failed at
the end and the summary page lists rows per file, VHR snapshots and dbt results.

The repository is public, so the release assets are public too. All of it is open government data
(CC BY 4.0).

## One-off: seed the state from the Mac
Do this once before the first Actions run, so GitHub continues the VHR history from 19 Dec 2026
instead of starting again. Needs the GitHub CLI: `brew install gh`, then `gh auth login`.
```bash
cd "<repo>"
scripts/state.sh unpack   # only records the baseline (no state.tar.gz yet)
scripts/state.sh pack
scripts/state.sh upload
```
Check: the repository's Releases page shows `pipeline-state` with `state.tar.gz`.

## Restore the latest state to the Mac
```bash
scripts/state.sh download && scripts/state.sh unpack && dbt build --project-dir dbt --profiles-dir dbt
```
This overwrites `data/raw` and `data/landing` with the copy from GitHub.

## Recover from a bad run
Download an older dated copy from the release page, rename it `state.tar.gz`, then
`scripts/state.sh unpack`, check the data, and `scripts/state.sh pack && scripts/state.sh upload`.

## Known limits
- The every-3rd-week rule uses the ISO week number, so the gap is 1–3 weeks around New Year.
- Not yet verified that ABS and DFFH accept requests from GitHub's servers; the first manual run will tell.
