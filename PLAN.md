# Melbourne Housing Stress Tracker — Project Plan

> Living plan. Update this file whenever a decision changes.
> Owner: Tony · Last updated: 2026-12-09

## 1. Goal

**Where in Melbourne is housing pressure building, how fast, and what can renters do about it?**

This is a personal portfolio project aimed at data engineering / data science roles in Australia. It runs automatically on near-zero-cost cloud infrastructure.

Questions the product must answer:

1. Are rents in each council area (LGA) rising faster or slower than inflation (real rent)?
2. Where does rent take the largest share of household income?
3. Is demand for social housing and homelessness support rising or falling?
4. What are rents likely to do over the next 2–4 quarters?
5. What rights do renters have under current Victorian law? (answered via chat)
6. Given my budget, bedrooms and workplace, which suburbs suit me now and over the next year? (Rent Finder)

**Definition of done**
- The pipeline runs on its schedule (every 3 weeks) with no manual steps.
- Every dbt test passes before anything is published.
- The website is public over HTTPS.
- The chat agent scores ≥ 80% on the evaluation question set.

## 2. Data sources

The full registry (23 sources, S01–S23, with links, licences and verification status) lives in the source-tracking Google Sheet. It will move into `extractors/sources.yml` as the machine-readable list (decision D4). This table lists the sources by phase.

| ID | Source | Access | Frequency | Phase |
|---|---|---|---|---|
| S01 | Homes Victoria Rental Report: median rents by LGA | XLSX via DataVic CKAN `package_show`. The file URL changes every quarter; one file holds Jun 1999 → latest | Quarterly, ~4–5 month lag | 0 |
| S04 | ABS CPI, Melbourne | ABS Data API `ABS,CPI,2.0.0`, key `1.10001.10.2.Q`. Base Sep 2025 = 100; full monthly CPI since Oct 2025 | Monthly + quarterly | 0 |
| S03 | Affordable lettings by LGA (Rental Report data tables) | XLSX via CKAN | Quarterly | 1 |
| S05–S06 | ABS Census 2021 by LGA (G02, G33, G37, G40) | ABS Data API | Once | 1 |
| S08 | ABS Wage Price Index, Victoria | ABS Data API `ABS,WPI,1.2.0` | Quarterly | 1 |
| S09 | SEIFA 2021 by LGA | XLSX | Once | 1 |
| S10–S11 | ASGS LGA boundaries 2021 + 2026 | SHP ZIP | Per edition | 1 |
| S02 | Homes Victoria Rental Report: moving annual rents by suburb | XLSX via CKAN | Quarterly | 1 (Rent Finder, suburb forecast) |
| S24 | ABS Suburbs and Localities (SAL) boundaries | SHP ZIP; suburb centroids | Per edition | 1 (Rent Finder) |
| S12 | Victorian Housing Register | Scrape HTML. Only the last 5 quarters are shown, so snapshot on every run | ~Quarterly | 1 (start snapshots early) |
| S07 | Rent affordability (RAID) by LGA | BCARR file or ABS TableBuilder, one-off | Once | 2 |
| S13–S15 | RoGS Part G (homelessness, housing, CRA) | CSV; URL carries a VersionId, so discover it from the section page | Yearly | 2 |
| S16 | ABS Estimating Homelessness 2021 by LGA | XLSX | Once | 2 |
| S17 | AIHW Specialist Homelessness Services | PDF / XLSX | Yearly | 2 |
| S18–S20 | Consumer Affairs Victoria, Residential Tenancies Act 1997 (v115), Housing Statement | HTML / PDF for RAG | When changed | AI |
| S25 | Victorian public transport GTFS (Transport Victoria open data) | GTFS ZIP | Weekly | 3 (commute times) |
| S26 | Geocoding of the user's workplace (e.g. Nominatim / OpenStreetMap) | API, rate-limited, attribution required | On request | 1 (Rent Finder) |
| S27 | Listing sites (realestate.com.au, Domain) | **Deep links only**: pre-filled search URLs; no scraping, no stored listings | — | 1 (Rent Finder) |
| S21–S23 | Property Sales Report, DSS payments, City of Melbourne dwellings | Various | — | After MVP |

Most sources are CC BY 4.0; the licence of each is tracked in the sheet.

**Not used as data:** Domain, REA or SQM. They have no free API for individuals, and their terms prohibit scraping. Rent Finder only builds search links to their sites (D12); listings may be shown in-app only through an officially approved API.

## 3. Architecture

Key decisions are recorded in §15 (Decision log).

```
GitHub Actions (every 3 weeks: weekly Monday 06:00 cron that skips 2 of 3 weeks, plus manual runs)
 └─ Dagster job, executed inside the runner (no always-on server)
     1. Extractors: discover current file URL → download → hash
        (unchanged → stop)              raw files + Parquet landing
     2. dbt build + tests on DuckDB (staging → marts)
          ├─ a test fails → stop, email alert; dashboard keeps the last good data
          └─ all pass ↓
     3. ML jobs (Phase 1+, only when rent data changed): candidate forecast models
        → backtest → pick the best (LGA + suburb level), clusters, anomaly checks
     4. RAG prep (Phase 2+, only when policy docs changed): fetch → chunk → embed
     5. Export marts + forecasts → JSON → commit to frontend → Cloudflare Pages rebuilds
     6. Save state between runs (DuckDB, Parquet, manifests, model files):
        Phase 0–1 → GitHub Release asset (no cloud account needed);
        Phase 2+  → OCI Object Storage, also the hand-off point to the VM (D13)

React site (static, Cloudflare Pages)
  ├─ Dashboard pages read JSON
  ├─ Rent Finder v1 runs in the browser (filter + score suburbs, forecast,
  │   distance to workplace, links to listing-site searches)
  └─ Ask page ──► api.<domain>

OCI VM (Phase 2+ only): pulls new files from Object Storage (no DB port exposed)
  Caddy → Agent API (FastAPI: SQL · forecast · RAG · Rent Finder v2 with PT commute times)
            └─ Postgres + pgvector (copy of marts + policy chunks)
```

### Tech stack

| Layer | Tool |
|---|---|
| Extract | Python 3.13 (pinned in `.python-version` and CI), requests, pandas, openpyxl |
| Source registry | `extractors/sources.yml` (generated from the tracking sheet) |
| Storage | Parquet (raw/landing); DuckDB warehouse (Phase 0–1); Postgres + pgvector on the VM for the agent (Phase 2+) |
| Transform + tests | dbt (`dbt-duckdb`; `dbt-postgres` target added in Phase 2) |
| Orchestration | Dagster job definitions, run on a schedule by GitHub Actions; `dagster dev` locally for the UI |
| ML | Pluggable forecast models (LightGBM, ETS/ARIMA, naive baselines…) behind one `fit`/`predict` interface; scikit-learn |
| AI | LLM API (small model, e.g. Claude Haiku), `bge-small` embeddings on CPU, pgvector |
| API | FastAPI |
| Frontend | React + Vite (TypeScript), Tailwind CSS, Observable Plot or Recharts |
| Infra | GitHub Actions (pipeline); OCI Always Free Ampere A1 VM, Docker Compose, Terraform, Caddy (Phase 2+) |
| Hosting (UI) | Cloudflare Pages |
| CI/CD | GitHub Actions |

## 4. Outputs

### dbt marts

| Table | Grain | Key columns |
|---|---|---|
| `fct_real_rent_lga` | LGA × dwelling type × quarter (D15) | nominal rent, real rent (in latest rent-quarter dollars), `base_quarter`, nominal and real YoY % |
| `dim_lga` | LGA × ASGS year | `(lga_code, asgs_year)`, name, region, 2021↔2026 crosswalk, SEIFA, homelessness 2021 |
| `fct_affordability_lga` | LGA × quarter | `rent_to_income_est` (median rent ÷ Census 2021 income indexed by WPI; labelled as an estimate), stress level |
| `fct_affordable_lettings_lga` | LGA × quarter | share of new lettings affordable to low-income households (S03) |
| `fct_housing_demand` | period × metric × source (state level) | VHR applications (quarterly), homelessness support (yearly) |
| `lga_stress_summary` | LGA (latest quarter) | composite stress score, rank, 1y / 3y change |
| `rent_finder_suburbs` | suburb × dwelling type | current rent, selected forecast, centroid, cluster; exported as JSON for Rent Finder |
| `meta_data_freshness` | source | latest period, load time, row count, test result |

### ML outputs

| Table | Content |
|---|---|
| `ml_rent_forecast` | 4-quarter rent forecast per LGA and per suburb × dwelling type from **every** candidate model, with prediction intervals; `is_selected` marks the backtest winner |
| `ml_model_metrics` | MAE / MAPE of every candidate model vs naive baseline, per retrain; which model won |
| `ml_lga_clusters` | Cluster per LGA + cluster profile |
| `ml_anomalies` | Unusual values and revised historical figures |

### Final products
- Public website: static React dashboard, Rent Finder and chat page
- LLM-written quarterly summary, regenerated when new data arrives
- Public GitHub repo: README, architecture diagram, dbt docs, agent evaluation results

## 5. Website

Design reference: the UI canvas (Overview + Ask pages).

| Page | Features | Answers |
|---|---|---|
| 1. Overview | 4 KPI cards; LGA tile map coloured by stress score (click to select an area); top-8 real-rent-growth ranking; nominal vs real rent chart; quarterly summary | Where is pressure highest? |
| 2. Rents | Time series, nominal/real toggle, compare multiple LGAs, filter by dwelling type | Are rents beating inflation? |
| 3. Affordability | LGAs ranked by rent-to-income; highlight above 30% (rental stress); rent vs income scatter | Where are renters most stressed? |
| 4. Forecast | 4-quarter forecast with intervals from the selected (best) model by default; a "Compare models" panel lets users toggle other models' forecasts on the same chart and see each model's backtest error vs baseline; cluster map | What comes next? Why this model? |
| 5. Rent Finder | Inputs: weekly budget, bedrooms / dwelling type, workplace address, max commute, weights. Output: ranked suburbs with current rent, 4-quarter forecast + interval, % of budget now and in a year, chance of exceeding budget, distance (v1) or public-transport time (v2), reasons, and links to matching searches on listing sites | Which suburbs suit me? |
| 6. Ask | Chat with the agent; answers show tables/charts, the SQL used and cited sources; suggested questions | What are my rights? How is area X doing? |

**Shared features:** global LGA/period filters, CSV download for every table, a data-freshness panel, an About page (sources, licences, method).

**Chat limits:** 20 questions per user per day, plus a monthly API spend cap.

## 6. AI components

All AI runs as steps inside the pipeline. When new data lands, Dagster retrains the models, refreshes the clusters, re-runs anomaly checks and regenerates the summary.

| Component | Approach | Quality measure |
|---|---|---|
| Rent forecast | Several candidate models (LightGBM global model, ETS/ARIMA, naive and seasonal-naive) at LGA and suburb level; each retrain backtests all and keeps the best | MAE / MAPE on time-based backtest |
| Rent Finder | Filter (forecast rent within budget, commute limit) + transparent weighted score (budget margin, commute, rent stability); clusters suggest similar cheaper suburbs. No supervised recommender: there are no labels; revisit if click feedback is collected | Sanity checks on known cases; user feedback |
| LGA clustering | K-means on real rent, growth, rent-to-income | Silhouette score + interpretable cluster names |
| Anomaly detection | Compare each release with the previous one | Alerts logged to `ml_anomalies` |
| Policy RAG | 10–20 documents → chunks → `bge-small` → pgvector | Citation accuracy on eval set |
| Text-to-SQL | LLM writes SQL over dbt marts using dbt column docs; read-only user, SELECT only | Share of correct numeric answers |
| Agent | LLM with 4 tools (SQL, forecast, RAG, Rent Finder); answers cite sources | 40-question eval set, target ≥ 80% correct |

LLMs run through an API, not on the VM: the VM has only 2 OCPUs and no GPU.

## 7. Deployment

- **Pipeline:** GitHub Actions runs the Dagster job weekly on free runner minutes. No server is needed in Phase 0–1.
- **Dashboard:** static site on Cloudflare Pages. It keeps working even if anything else is down.
- **Backend (Phase 2+):** one OCI Always Free Ampere A1 VM (2 OCPU / 12 GB RAM, ARM64, Melbourne or Sydney region), only for the chat agent.

| Container (VM, Phase 2+) | Est. RAM | Role |
|---|---|---|
| Postgres + pgvector | ~1.5 GB | Copy of marts, vector store |
| Agent API (FastAPI) | ~0.5 GB | LLM calls, rate limiting, 4 tools (SQL, forecast, RAG, Rent Finder) |
| Embedding model | ~0.5 GB | Embeds questions and documents |
| Caddy | < 0.1 GB | HTTPS for `api.<domain>` |
| **Total** | **~2.5–3 GB / 12 GB** | Headroom for OS and cache |

RAM figures are estimates, not measured. Set `mem_limit` per container.

### Deploy steps
1. Phase 0: `.github/workflows/pipeline.yml` (cron + manual trigger): extractors → `dbt build` (JSON export to be added). Raw files, manifests, VHR snapshots and Parquet are kept between runs as a GitHub Release asset (D13, D18; runbook `docs/ops/pipeline.md`). The DuckDB file is rebuilt each run.
2. Connect the frontend to Cloudflare Pages and point `<domain>` at Pages. The pipeline commits new JSON; Pages rebuilds.
3. Phase 2: Terraform creates the VCN, subnet, security list (ports 22, 80 and 443 only), the A1 VM and the bucket.
4. `docker compose up -d` on the VM: Postgres + pgvector, Agent API, Caddy. A small job on the VM checks Object Storage (e.g. hourly) and loads new marts, forecasts and embeddings into Postgres. Nothing pushes into the VM, so no database port is exposed.
5. Point `api.<domain>` at the VM. Caddy obtains HTTPS automatically. CORS allows only the dashboard domain.
6. On every PR, GitHub Actions runs pytest, `dbt build` on fixtures and the frontend build.

### Security
- SSH with keys only. The Dagster UI runs locally (`dagster dev`), never exposed publicly.
- OCI and LLM keys live in GitHub Actions secrets or `.env` (never committed) / OCI Vault.
- The agent uses a read-only Postgres user restricted to SELECT on the marts schema, with a statement timeout and row limit.

## 8. Monthly cost (approximate — verify current pricing before signing up)

| Item | A. Minimum | B. Recommended | C. Fallback (off OCI) |
|---|---|---|---|
| Pipeline runner | GitHub Actions free minutes: $0 | $0 | $0 |
| Server (Phase 2+: DB, agent API) | OCI Always Free: $0 | $0 | ARM VM elsewhere: ~US$5–12 |
| Dashboard hosting | Cloudflare Pages free: $0 | $0 | $0 |
| Storage | Free tier: $0 | $0 | Included |
| Domain + HTTPS | Free subdomains: $0 | Own .com: ~US$1/mo (~US$10–15/yr) | ~US$1/mo |
| LLM API | Chat off, summaries only: < US$0.50 | ~500 questions/mo with cap: ~US$2–4 | ~US$2–4 |
| Embeddings, monitoring, CI | $0 | $0 | $0 |
| **Total / month** | **~US$0–0.50** | **~US$3–5** | **~US$8–17** |

**Guardrails**
- Set an LLM API spend limit and a per-user question limit.
- Stay within Always Free resources, or enable an OCI budget alert if you upgrade to Pay-As-You-Go.

## 9. Operations

Expected effort is about **1–2 hours per quarter**. Everything else runs on its own.

| Task | When | Automated? |
|---|---|---|
| Check sources, load, build | Every 3 weeks, Monday 06:00 (Melbourne) | Yes (GitHub Actions → Dagster job) |
| VHR page snapshot | Every run (page keeps 5 quarters, so 3 weeks is safe) | Yes |
| dbt tests | Every build | Yes. A failure blocks publish and sends an email alert |
| Retrain + backtest candidate models, refresh clusters, anomaly check, LLM summary | When new rent data arrives (~quarterly) | Yes |
| Export JSON → redeploy dashboard | After a successful build | Yes (pipeline + Cloudflare Pages) |
| Save DuckDB + Parquet state (GitHub Release asset; OCI Object Storage from Phase 2) | Every run | Yes |
| Postgres backup (Phase 2+) | Daily, keep 14 copies | Yes (cron + `pg_dump`) |
| Uptime check | Every 5 min | Yes (Healthchecks.io / UptimeRobot) |
| OS + image updates | Monthly | Semi (unattended-upgrades) |
| Fix parsers when a source changes format | When tests fail | No |
| Update RAG policy documents | When renting law changes | No |
| Re-run agent evaluation | On prompt or model change | Yes (GitHub Actions) |

**OCI idle reclamation:** Oracle may reclaim an Always Free VM if CPU, network and memory all stay below 20% for 7 days. A VM that only serves the chat agent is mostly idle, so this risk is higher: upgrade to Pay-As-You-Go (still free within the Always Free limits) with a budget alert. The pipeline and dashboard do not depend on the VM.

## 10. Roadmap (~13 weeks part-time)

| Phase | Weeks | Scope | Exit gate |
|---|---|---|---|
| 0. Core pipeline | 1–4 | Rent + CPI → dbt (DuckDB, `fct_real_rent_lga`) → JSON → React dashboard on Cloudflare; scheduled by GitHub Actions (no cloud account needed) | Runs unattended, all tests pass |
| 1. Affordability + ML | 5–6 | Census + WPI → `fct_affordability_lga`, `dim_lga` with crosswalk; pluggable forecast models with backtest selection (LGA + suburb), model comparison panel, LGA clustering, anomaly checks; add S02 suburb rents | Best model beats naive baseline (or the result is reported honestly) |
| 1.5 Rent Finder v1 | 7–8 | In-browser filter + score of suburbs, forecast integration, distance to workplace (geocoding), listing-site search links | Sensible results on a set of hand-checked cases |
| 2. RAG + SQL | 9–10 | OCI VM + Postgres/pgvector (pulls from Object Storage), policy docs → pgvector, text-to-SQL, add RoGS + AIHW data | Answers cite sources |
| 3. Agent | 11–12 | 4-tool agent, 40-question eval set, quarterly summary; Rent Finder v2 with public-transport commute times (GTFS) | ≥ 80% correct |
| 4. Polish | 13 | README, architecture diagram, demo video, LinkedIn post | — |

Each phase ends with a working demo. Phase 0 is mandatory; you can stop after any later phase and still have something to show. Rent Finder is the most likely source of scope creep: start it only after Phase 0 is stable.

## 11. Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| Source changes its file format | High | dbt tests block publishing; raw files kept for reprocessing |
| Source URLs change with every release (Rental Report, RoGS, AIHW) | High | Each extractor discovers the current link first (CKAN `package_show` or landing page), then hashes the content |
| LGA codes differ (Census/SEIFA 2021 vs boundaries 2026) | High | `dim_lga` keyed by `(lga_code, asgs_year)` with a crosswalk |
| OCI reclaims the VM or A1 capacity runs out | Medium | Only the chat is affected: pipeline runs on GitHub Actions, dashboard on Cloudflare; rebuild with Terraform + Docker in ~30 min; fallback C |
| Scope creep (Rent Finder, listings, commute times) | High | Each phase is a standalone demo; Rent Finder starts after Phase 0; cut v2 / phase 4 first |
| Listing-site terms (REA, Domain) | Medium | Deep links only; no scraping or stored listings; in-app listings only via an approved API |
| Suburb-level data is sparse (suppressed cells, grouped suburbs) | Medium | Fall back to LGA forecast when a suburb series is too short; show the level used |
| Forecast is weak despite ~109 quarters per LGA (regime changes: COVID, 2022–23 surge) | Medium | Global model; report honestly if it doesn't beat the baseline |
| Agent invents numbers or misstates the law | Medium | Always show the SQL and sources; "not legal advice" notice |
| LLM API abuse drives up cost | Low | Per-IP rate limit, monthly spend cap |

## 12. Conventions

- Python 3.13 (pinned in `.python-version`; CI uses the same version; needs dbt-core ≥ 1.11) with type hints. Each extractor is one module exposing `fetch()`, `parse()` and `run()`.
- Loads are idempotent: keep raw files, write a manifest, and fully reload per release because sources revise history.
- dbt: `stg_*` are views; `fct_*` / `dim_*` / `ml_*` are tables. Every model has not_null/unique tests on its keys, plus business-rule tests.
- Everything must fit in 12 GB RAM. No Spark cluster, no multi-broker Kafka, no local LLM.
- Synthetic data is always labelled SYNTHETIC and never presented as real figures.
- Never commit secrets or files under `data/`.
- Every source gets an entry in `extractors/sources.yml` and a layout note in `docs/sources/`.
- Every working session (chat or Claude Code) updates `CLAUDE.md` (current state + work log) and §13 below; decision changes go into §15.

## 13. Current status

- [x] Topic, scope and architecture decided (decision log in §15)
- [x] Folder structure created (extractors, dbt, orchestration, ml, agent, frontend, infra, docs, tests, scripts)
- [x] Data source tracking sheet (Google Sheet, 23 sources S01–S23 + glossary + check list)
- [x] UI design (Overview + Ask) on the design canvas
- [x] S01 extractor (`extractors/rent.py`) runs on real data: 60,277 rows, 79 LGAs, 109 quarters (Jun 1999–Jun 2026), 7 dwelling types; 5 pytest tests pass (2026-12-03). Layout in `docs/sources/`
- [x] S04 CPI extractor (`extractors/cpi.py`) runs on real data: 313 quarters (1948-Q3 to 2026-Q3), 5 pytest tests pass (2026-12-05). Layout in `docs/sources/`
- [x] dbt staging: `stg_rent`, `stg_cpi` on DuckDB, 17 checks pass (2026-12-05)
- [x] dbt mart `fct_real_rent_lga` + tests (D15); full `dbt build` 29/29 passes (2026-12-09)
- [x] `extractors/sources.yml`, shared `extractors/common.py` and one-command `python -m extractors.run` (2026-12-09)
- [x] S12 VHR extractor (`extractors/vhr.py`, snapshot history) + `stg_vhr`; tested on a real page capture, `dbt build` 42 pass + 1 expected warn (2026-12-19)
- [x] S08 WPI Victoria extractor (`extractors/wpi.py`) + `stg_wpi` (2026-12-20)
- [x] S05–S06 Census 2021 by LGA (`extractors/census.py`, G02/G33/G37/G40) + 4 staging models (2026-12-20)
- [x] S09 SEIFA 2021, S10–S11 LGA 2021/2026 (`extractors/seifa.py`, `extractors/boundaries.py`) + mart `dim_lga` (D17) (2026-12-20)
- [x] S03 affordable lettings + S02 suburb rents (`extractors/affordable.py`, `extractors/suburb_rents.py`, shared `homes_vic.py`) (2026-12-20)
- [x] GitHub Actions: `pipeline.yml` (every 3 weeks + manual) and `ci.yml` (pytest + dbt parse), state in release `pipeline-state` (D18) (2026-12-30; first run pending)
- [ ] Census + WPI → `fct_affordability_lga` (`dim_lga` done, D17)
- [ ] Start VHR snapshots: first live run on Tony's Mac; keep `data/raw/s12_vhr/` across Actions runs (D13)
- [ ] Forecast model interface + backtest selection (Phase 1)
- [ ] Rent Finder v1: S02 suburb rents, SAL centroids, geocoding, scoring, listing-site links (Phase 1.5)
- [ ] React frontend from the design + JSON export step → Cloudflare Pages
- [ ] Phase 2: Terraform + OCI VM, Postgres + pgvector for the agent

Note: a synthetic-data skeleton (dbt models + 17 tests, Dagster definitions, storage/manifest helper) exists outside the repo in `housing-stress-tracker.zip` from a chat session. Port pieces when useful; never unzip it over the repo.

## 14. Open questions

- Which OCI home region does the account use (Melbourne or Sydney), and does it have A1 capacity?
- Framing: all of Melbourne by LGA, or a student lens around university areas?
- Domain name?
- Exact search-URL formats for realestate.com.au and Domain (verify before building links); does Domain's developer API accept individual projects?
- Rent Finder scoring weights: defaults and which ones users can change.

## 15. Decision log

Add a row whenever an architectural decision is made or changed. Newest first.

| # | Date | Decision | Why | Revisit when |
|---|---|---|---|---|
| D18 | 2026-12-30 | No Dagster in Phase 0: GitHub Actions runs `python -m extractors.run` then `dbt build` directly (`pipeline.yml`); `ci.yml` runs pytest + `dbt parse` on every push. State tarball in the `pipeline-state` release with 6 dated backups and a guard against losing VHR snapshots | The pipeline has two steps and one command already orchestrates the sources; Dagster adds setup without value until ML/export steps depend on each other | Phase 1 adds forecasting and JSON export with real dependencies, or runs need partial re-execution |
| D17 | 2026-12-20 | `dim_lga` (mart, 79 rows, ASGS 2026) is the single LGA key table: `lga_code_2026` for the map, `lga_code_2021` for Census/SEIFA, `lga` = rent-data name. 2021→2026 code changes live in a dbt seed (only Moreland→Merri-bek in Victoria). Boundaries come from the ABS ArcGIS map service as simplified GeoJSON (~160 KB) | Checked: Victorian LGAs did not change shape 2021–2026, so no area apportioning is needed; the map service avoids a large shapefile ZIP and GIS dependencies | ABS changes a Victorian LGA, or the map service stops working (fallback: ABS boundary ZIP + mapshaper) |
| D16 | 2026-12-09 | Build order: pull the remaining Phase 0–1 tabular sources and build their marts first, then the GitHub Actions workflow, then JSON export and the dashboard | Automating two sources adds little; one pass over a complete pipeline is simpler | Source work stalls and a visible demo is needed sooner |
| D15 | 2026-12-09 | `fct_real_rent_lga` grain is LGA × dwelling type × quarter; real rent is in the dollars of the latest rent quarter (stored as `base_quarter`); suppressed rows are kept with NULL values | The source has 7 dwelling types that forecasts and Rent Finder need; latest-quarter dollars are easy to read; gaps stay visible | A fixed base is needed to compare figures across releases |
| D14 | 2026-12-03 | The Forecast page shows the backtest winner by default and a "Compare models" panel with every candidate's forecast and error; users never need to pick a model | Transparency and a good demo; non-technical users still see one answer | JSON size becomes a problem |
| D13 | 2026-12-03 | Pipeline state between runs is a GitHub Release asset in Phase 0–1; OCI Object Storage from Phase 2 (also the VM hand-off) | Phase 0 should need no cloud account; data is a few hundred KB | State grows beyond release-asset limits |
| D12 | 2026-12-03 | Listing sites (realestate.com.au, Domain) are reached through pre-filled search links only; no scraping, no stored listings | Their terms prohibit scraping; APIs are partner-only | An official API is approved |
| D11 | 2026-12-03 | The VM pulls new data (marts, forecasts, embeddings) from OCI Object Storage; GitHub Actions never pushes into the VM | No database port exposed; one hand-off point for dashboard and VM | Near-real-time updates are needed |
| D10 | 2026-12-03 | Rent Finder = filter + transparent weighted score, with ML used for forecasts and similarity; v1 runs in the browser, v2 (PT commute) on the VM | No labels exist for a supervised recommender; explainable results; v1 needs no server | Click feedback becomes available (learning-to-rank) |
| D9 | 2026-12-03 | Forecasting is model-agnostic: candidate models share a `fit`/`predict` interface; each retrain backtests all and keeps the best | LightGBM is not guaranteed to win on ~109 quarters; easy to swap models | — |
| D8 | 2026-12-03 | Pipeline runs every 3 weeks (weekly cron that skips 2 of 3 weeks) plus manual runs | Sources publish monthly or quarterly; VHR keeps 5 quarters, so nothing is lost | A source starts publishing weekly |
| D7 | 2026-12-03 | `dim_lga` keyed by `(lga_code, asgs_year)` with a 2021↔2026 crosswalk | Census and SEIFA use LGA 2021 codes; current boundaries are LGA 2026 | ABS releases new LGA editions |
| D4 | 2026-12-03 | `extractors/sources.yml` is the machine-readable source registry; the Google Sheet tracks progress for humans; §2 summarises | Three source lists (plan, sheet, code) were drifting | — |
| D3 | 2026-12-03 | DuckDB is the warehouse for Phase 0–1; Postgres + pgvector is added on the VM only for the agent (Phase 2+) | ~60k rows; dbt switches targets via `profiles.yml`; fewer moving parts early | Concurrent writes or heavy agent load |
| D2 | 2026-12-03 | The pipeline runs on GitHub Actions (Dagster job executed in the runner) instead of Dagster on an always-on VM | Weekly job of a few minutes on tiny data; removes an always-on server and its failure modes | Runs exceed Actions limits or need sub-daily schedules |
| D6 | 2026-12-01 | CPI from dataflow `ABS,CPI,2.0.0`, base Sep 2025 = 100; never mix files from before and after the rebase | ABS rebased and moved to a full monthly CPI | ABS bumps the dataflow version |
| D5 | 2026-12-01 | Every extractor: discover the current URL → download → hash → full reload per release | URLs change per release; sources revise history | — |
| D1 | 2026-12-01 | React + Tailwind static dashboard on Cloudflare Pages instead of Streamlit | Design quality; dashboard survives VM outages | — |
