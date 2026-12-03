# Melbourne Housing Stress Tracker — Project Plan

> Living plan. Update this file whenever a decision changes.
> Owner: Tony · Last updated: 2026-12-03

## 1. Goal

**Where in Melbourne is housing pressure building, how fast, and what can renters do about it?**

This is a personal portfolio project aimed at data engineering / data science roles in Australia. It runs automatically on near-zero-cost cloud infrastructure.

Questions the product must answer:

1. Are rents in each council area (LGA) rising faster or slower than inflation (real rent)?
2. Where does rent take the largest share of household income?
3. Is demand for social housing and homelessness support rising or falling?
4. What are rents likely to do over the next 2–4 quarters?
5. What rights do renters have under current Victorian law? (answered via chat)

**Definition of done**
- The pipeline runs weekly with no manual steps.
- Every dbt test passes before anything is published.
- The website is public over HTTPS.
- The chat agent scores ≥ 80% on the evaluation question set.

## 2. Data sources

| Source | Content | Access | Frequency | Licence | Main risk |
|---|---|---|---|---|---|
| Homes Victoria Rental Report | Median rent + new lettings by LGA and dwelling type | XLSX via DataVic CKAN API | Quarterly, ~4–5 month lag | CC BY 4.0 | Wide Excel layout that changes occasionally |
| ABS CPI (Melbourne) | Consumer price index | ABS Data API (SDMX, no key) | Quarterly / monthly | Check ABS terms | Series codes may change |
| ABS Census 2021 | Household income, renter share by LGA | ABS API / DataPacks | Once (5-yearly) | CC BY 4.0 | Income is dated; needs wage indexing |
| Victorian Housing Register | Social housing applications | Scrape HTML tables | ~Quarterly | To verify | Figures revised; HTML may change |
| AIHW Specialist Homelessness Services | People seeking homelessness support (VIC) | Download data tables | Yearly | To verify | State level only |
| Consumer Affairs Victoria | Renting rules, tenant rights | Saved HTML/PDF (for RAG) | When law changes | Check terms | Must record effective dates |
| Housing Statement + methodology docs | Housing policy, how figures are produced | Saved PDF (for RAG) | Occasionally | Check terms | Long documents; chunk carefully |

**Not used:** Domain, REA or SQM. They have no free API for individuals, and their terms prohibit scraping.

## 3. Architecture

```
Data sources ──► Python extractors ──► raw files + Parquet (OCI Object Storage)
                 (new-release check            │
                  via data hash)               ▼
                                   dbt: staging → marts (+ data tests)
                                               │
                                     Postgres + pgvector
                                ┌──────────────┼──────────────────┐
                                ▼              ▼                  ▼
                         ML jobs         JSON export        Agent API (FastAPI)
                    (forecast, clusters,       │              SQL · forecast · RAG
                     anomalies)                ▼                  │
                                   React dashboard (static)       │
                                   on Cloudflare Pages ◄──────────┘ (Ask page)

Orchestration: Dagster (weekly; rebuilds only when data changed)
```

### Tech stack

| Layer | Tool |
|---|---|
| Extract | Python 3.12, requests, pandas, openpyxl |
| Storage | Parquet (raw/landing), Postgres + pgvector (warehouse) — DuckDB for local dev |
| Transform + tests | dbt |
| Orchestration | Dagster |
| ML | LightGBM, scikit-learn |
| AI | LLM API (small model, e.g. Claude Haiku), `bge-small` embeddings on CPU, pgvector |
| API | FastAPI |
| Frontend | React + Vite (TypeScript), Tailwind CSS, Observable Plot or Recharts |
| Infra | OCI Always Free Ampere A1 VM, Docker Compose, Terraform, Caddy |
| Hosting (UI) | Cloudflare Pages |
| CI/CD | GitHub Actions |

## 4. Outputs

### dbt marts

| Table | Grain | Key columns |
|---|---|---|
| `fct_real_rent_lga` | LGA × quarter | nominal rent, real rent, YoY % change |
| `fct_affordability_lga` | LGA × quarter | rent / household income (%), stress level |
| `fct_housing_demand` | quarter (state) | VHR applications, homelessness support |
| `lga_stress_summary` | LGA (latest quarter) | composite stress score, rank, 1y / 3y change |
| `meta_data_freshness` | source | latest period, load time, row count, test result |

### ML outputs

| Table | Content |
|---|---|
| `ml_rent_forecast` | 4-quarter rent forecast per LGA with prediction intervals |
| `ml_model_metrics` | MAE / MAPE vs naive baseline, per retrain |
| `ml_lga_clusters` | Cluster per LGA + cluster profile |
| `ml_anomalies` | Unusual values and revised historical figures |

### Final products
- Public website: static React dashboard + chat page
- LLM-written quarterly summary, regenerated when new data arrives
- Public GitHub repo: README, architecture diagram, dbt docs, agent evaluation results

## 5. Website

Design reference: the UI canvas (Overview + Ask pages).

| Page | Features | Answers |
|---|---|---|
| 1. Overview | 4 KPI cards; LGA tile map coloured by stress score (click to select an area); top-8 real-rent-growth ranking; nominal vs real rent chart; quarterly summary | Where is pressure highest? |
| 2. Rents | Time series, nominal/real toggle, compare multiple LGAs, filter by dwelling type | Are rents beating inflation? |
| 3. Affordability | LGAs ranked by rent-to-income; highlight above 30% (rental stress); rent vs income scatter | Where are renters most stressed? |
| 4. Forecast | 4-quarter forecast with intervals; model error vs baseline; cluster map | What comes next? |
| 5. Ask | Chat with the agent; answers show tables/charts, the SQL used and cited sources; suggested questions | What are my rights? How is area X doing? |

**Shared features:** global LGA/period filters, CSV download for every table, a data-freshness panel, an About page (sources, licences, method).

**Chat limits:** 20 questions per user per day, plus a monthly API spend cap.

## 6. AI components

All AI runs as steps inside the pipeline. When new data lands, Dagster retrains the models, refreshes the clusters, re-runs anomaly checks and regenerates the summary.

| Component | Approach | Quality measure |
|---|---|---|
| Rent forecast | One global LightGBM model across LGAs (lag features + CPI); compare with naive and seasonal-naive | MAE / MAPE on time-based backtest |
| LGA clustering | K-means on real rent, growth, rent-to-income | Silhouette score + interpretable cluster names |
| Anomaly detection | Compare each release with the previous one | Alerts logged to `ml_anomalies` |
| Policy RAG | 10–20 documents → chunks → `bge-small` → pgvector | Citation accuracy on eval set |
| Text-to-SQL | LLM writes SQL over dbt marts using dbt column docs; read-only user, SELECT only | Share of correct numeric answers |
| Agent | LLM with 3 tools (SQL, forecast, RAG); answers cite sources | 40-question eval set, target ≥ 80% correct |

LLMs run through an API, not on the VM: the VM has only 2 OCPUs and no GPU.

## 7. Deployment

- **Dashboard:** static site on Cloudflare Pages. It keeps working even if the VM is down.
- **Backend:** one OCI Always Free Ampere A1 VM (2 OCPU / 12 GB RAM, ARM64, Melbourne or Sydney region).

| Container (VM) | Est. RAM | Role |
|---|---|---|
| Postgres + pgvector | ~1.5 GB | Warehouse, marts, vector store |
| Dagster (webserver + daemon) | ~1.5 GB | Scheduling, ingest, dbt, ML jobs, JSON export |
| Agent API (FastAPI) | ~0.5 GB | LLM calls, rate limiting, 3 tools |
| Embedding model | ~0.5 GB | Embeds questions and documents |
| Caddy | < 0.1 GB | HTTPS for `api.<domain>` |
| ML training (batch) | ~1–2 GB while running | Retrain forecast, clustering |
| **Total** | **~5.5–6.5 GB / 12 GB** | Headroom for OS and cache |

RAM figures are estimates, not measured. Set `mem_limit` per container.

### Deploy steps
1. Terraform creates the VCN, subnet, security list (ports 22, 80 and 443 only), the A1 VM and an Object Storage bucket.
2. Install Docker, clone the repo, run `docker compose up -d` (pipeline, Postgres, Agent API, Caddy).
3. Point `api.<domain>` at the VM. Caddy obtains HTTPS automatically. CORS allows only the dashboard domain.
4. Connect the frontend repo to Cloudflare Pages and point `<domain>` at Pages.
5. After each successful dbt build, Dagster exports JSON and commits it to the frontend repo. Cloudflare Pages then rebuilds.
6. GitHub Actions runs `dbt build`, tests and the frontend build on every PR. A merge to `main` deploys to the VM over SSH.

### Security
- SSH with keys only. The Dagster UI is reachable only via an SSH tunnel.
- LLM API key lives in `.env` (never committed) or OCI Vault.
- The agent uses a read-only Postgres user restricted to SELECT on the marts schema.

## 8. Monthly cost (approximate — verify current pricing before signing up)

| Item | A. Minimum | B. Recommended | C. Fallback (off OCI) |
|---|---|---|---|
| Server (pipeline, DB, API) | OCI Always Free: $0 | $0 | ARM VM elsewhere: ~US$5–12 |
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
| Check sources, load, build | Mondays 06:00 (Melbourne) | Yes (Dagster) |
| dbt tests | Every build | Yes. A failure blocks publish and sends an email alert |
| Retrain ML, refresh clusters, anomaly check, LLM summary | When new rent data arrives (~quarterly) | Yes |
| Export JSON → redeploy dashboard | After a successful build | Yes (Dagster + Cloudflare Pages) |
| Postgres backup to Object Storage | Daily, keep 14 copies | Yes (cron + `pg_dump`) |
| Uptime check | Every 5 min | Yes (Healthchecks.io / UptimeRobot) |
| OS + image updates | Monthly | Semi (unattended-upgrades) |
| Fix parsers when a source changes format | When tests fail | No |
| Update RAG policy documents | When renting law changes | No |
| Re-run agent evaluation | On prompt or model change | Yes (GitHub Actions) |

**OCI idle reclamation:** Oracle may reclaim an Always Free VM if CPU, network and memory all stay below 20% for 7 days. Keep the services running; if warned, consider upgrading to Pay-As-You-Go (still free within the Always Free limits) with a budget alert.

## 10. Roadmap (~11 weeks part-time)

| Phase | Weeks | Scope | Exit gate |
|---|---|---|---|
| 0. Core pipeline | 1–4 | Rent, CPI, Census → dbt → React dashboard → deploy on OCI + Cloudflare | Runs unattended, all tests pass |
| 1. ML | 5–6 | Forecast vs baseline, LGA clustering, anomaly checks | Model beats naive baseline (or the result is reported honestly) |
| 2. RAG + SQL | 7–8 | Policy docs → pgvector, text-to-SQL, add VHR + AIHW data | Answers cite sources |
| 3. Agent | 9–10 | 3-tool agent, 40-question eval set, quarterly summary | ≥ 80% correct |
| 4. Polish | 11 | README, architecture diagram, demo video, LinkedIn post | — |

Each phase ends with a working demo. Phase 0 is mandatory; you can stop after any later phase and still have something to show.

## 11. Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| Source changes its file format | High | dbt tests block publishing; raw files kept for reprocessing |
| OCI reclaims the VM or A1 capacity runs out | Medium | Dashboard keeps running on Cloudflare; rebuild with Terraform + Docker in ~30 min; daily backups; fallback C |
| Scope creep | High | Each phase is a standalone demo; cut phase 4 first |
| Too little data for a good forecast (~45 quarters per LGA) | Medium | Global model; report honestly if it doesn't beat the baseline |
| Agent invents numbers or misstates the law | Medium | Always show the SQL and sources; "not legal advice" notice |
| LLM API abuse drives up cost | Low | Per-IP rate limit, monthly spend cap |

## 12. Conventions

- Python 3.12 with type hints. Each extractor is one module exposing `fetch()`, `parse()` and `run()`.
- Loads are idempotent: keep raw files, write a manifest, and fully reload per release because sources revise history.
- dbt: `stg_*` are views; `fct_*` / `dim_*` / `ml_*` are tables. Every model has not_null/unique tests on its keys, plus business-rule tests.
- Everything must fit in 12 GB RAM. No Spark cluster, no multi-broker Kafka, no local LLM.
- Synthetic data is always labelled SYNTHETIC and never presented as real figures.
- Never commit secrets.

## 13. Current status

- [x] Topic, scope and architecture decided
- [x] Folder structure created (extractors, dbt, orchestration, ml, agent, frontend, infra, docs, tests, scripts)
- [x] Data source tracking sheet (Google Sheet, 23 sources S01–S23 + glossary)
- [x] Homes Victoria median-rent XLSX (Jun 2026) opened; layout recorded in `docs/sources/`
- [ ] Phase 0 skeleton: **not in this repo yet** (earlier note about a synthetic-data skeleton with extractors, dbt + DuckDB, Dagster and Streamlit was wrong; nothing of that exists here, `app.py` is empty)
- [x] UI design (Overview + Ask) on the design canvas
- [ ] Run extractors against real data (verify the Homes Victoria Excel parser and the ABS CPI series key)
- [ ] Add Census income → affordability mart
- [ ] Build React frontend from the design + JSON export step
- [ ] Switch warehouse from DuckDB to Postgres for deployment
- [ ] Terraform + deploy to OCI and Cloudflare Pages

## 14. Open questions

- Which OCI home region does the account use (Melbourne or Sydney), and does it have A1 capacity?
- Framing: all of Melbourne by LGA, or a student lens around university areas?
- Domain name?
