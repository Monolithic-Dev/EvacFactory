# EvacFactory

**A seeded test factory that draws hazard-aware evacuation floor plans, asks evacuation questions whose answers are computed and independently verified, and measures how frontier multimodal models fail, why, and what it would cost.**

Built for the **Innodata AI Hackathon, Track 2 (Visual Task Factory)**. Time box: Mon 23 Nov → submit Fri 4 Dec 2026.

## The problem it solves

Few tests of "can a model really read a diagram?" are trustworthy in settings where a wrong answer hurts. EvacFactory generates synthetic plans, questions and gold answers **by construction**, proves each item is valid without asking any model, and then runs real models on the exam.

## Key features (concrete)

- **12 skills** (reachability, nearest exit, distance from the scale bar, cut-off rooms, bottleneck door, wheelchair routing, hazard routing, compass orientation, legend counting, counterfactual, second-nearest exit, route verification) and **2 personas** (`default`, `wheelchair`).
- **Two independent oracles:** a graph oracle on the scene data and a pixel-derived oracle from a separately rasterised ID-buffer; disagreements are discarded and counted.
- **12 gates** (`G01…G12`): schema, margin, visibility, OCR legibility, oracle agreement, minimum stroke, balance, dedup, lexical leak, twin validity, determinism.
- **Metamorphic twins per question:** `flip` (one edit changes the answer), `dist` (irrelevant edit), `abl` (evidence hidden ⇒ "Cannot be determined"), `abl_ctrl` (irrelevant element hidden). A model must be right on all to earn the **genuine-vision score (GVS)**.
- **8 baselines** (`B01…B08`): blind, image-swap, straight-line nearest exit, majority prior, three learned-shortcut classifiers, random.
- **Human audit protocol** with an exact defect-rate upper bound on a frozen commit.
- **Evaluation harness** for ≥3 multimodal models: strict JSON, SQLite cache, resume, budget guard, graph-extraction probe (perception vs reasoning), failure attribution by faulty world models, consequence-weighted safety score.
- **Demo app** (generate, ask, ✓/✗, evidence overlay, door flip, persona switch, proof panel, results, Validity Card) with a fully **offline replay mode**.
- **Reusable engine:** a `Plugin` interface; a thin `gauge` family proves reuse.
- **One-command reproducibility:** `make verify SEED=7 N=50` needs **no API keys**.

## Tech stack summary

Python 3.11 (`uv`), pydantic v2, numpy/scipy/shapely, Pillow (rendering), networkx (Oracle 1), scipy sparse graph + ndimage (Oracle 2), Tesseract OCR, scikit-learn, DuckDB/Parquet, `httpx` async harness, FastAPI, React + TypeScript + Vite + Tailwind, Docker, GitHub Actions, pytest + Hypothesis + import-linter + gitleaks.

## What is in each document (`docs/`)

| File | What it covers |
|---|---|
| `prd.md` | Problem, goals/non-goals, personas, user stories, numbered requirements FR-01…FR-21, NFRs, scope tiers, success metrics |
| `architecture.md` | Pattern, system diagram (Mermaid), components, stack reasons, the key flow, trade-offs, production-scale note, security notes |
| `project-structure.md` | Repo layout, naming conventions, **canonical registry** (enums, skills, gates, constants, commands, env vars), day-one orientation |
| `generator-spec.md` | `SceneSpec`, knobs, layout algorithm, symbols and rendering rules, degradations, determinism, gauge plugin |
| `question-oracle-spec.md` | World rules, routing model, 12 skills, route verifier, Oracle 2, twins, severity, faulty world models |
| `validation-gates.md` | Gates G01–G12, baselines B01–B08, shortcut rule, human audit protocol, **Validity Card** spec |
| `data-model.md` | Entities, file layout, `Item`/`Response`/`Score` schemas, DuckDB tables, validation rules, schema evolution |
| `api-spec.md` | CLI, HTTP API (REST), Python `Plugin` and `ModelAdapter` interfaces |
| `evaluation-harness.md` | Prompts, runner, caching/budget, scoring, attribution, graph probe, latency/cost |
| `analysis-plan.md` | Pre-registered hypotheses H1–H6, statistics, exclusions, tables and figures |
| `ux-flows.md` | Demo screens and flows, states, accessibility, pitch and Q&A |
| `distribution.md` | What ships, submission mapping, judge quickstart, CI/release, rollback, cost, secrets |
| `edge-cases.md` | 48 cases (EC-01…EC-48) with required behaviour and fixes |
| `roadmap.md` | Squads SQ1–SQ10, day-by-day plan, tiers and cut order, demo script, post-hackathon plan |
| `testing.md` | Test layers, critical cases, property and metamorphic tests, manual QA, what is not tested |

## Run it locally (judge quickstart)

```bash
git clone <repo> && cd evac-factory
docker build -t evac-factory:1.0.0 .
docker run --rm -p 8000:8000 evac-factory:1.0.0 make demo      # offline replay demo at http://localhost:8000
docker run --rm evac-factory:1.0.0 make verify SEED=7 N=50     # regenerate + run all gates, no API keys
```

Development without Docker: `make setup && make test`. Generate a build: `make generate SEED=7 N=400`. Evaluate a model (keys via environment variables): `make eval MODEL=<id>`. Rebuild the Validity Card: `make report`.

## Reading order for a new engineer or coding agent

`prd.md` → `project-structure.md` (registry) → `architecture.md` → your squad's spec → `data-model.md` → `testing.md`.

## Team and roles

Ten squads (skills are not a constraint; merge squads if fewer people): **SQ1** generator · **SQ2** rendering · **SQ3** questions and Oracle 1 · **SQ4** independent verification (Oracle 2, gates) · **SQ5** harness · **SQ6** statistics and card · **SQ7** demo (API + web) · **SQ8** platform, CLI, CI, docs · **SQ9** reuse proof (gauge) · **SQ10** red team. Ownership details and deliverables are in `roadmap.md` §2.

## Honest limitations (also in `LIMITATIONS.md`)

Synthetic schematic plans are not real buildings; rooms are convex rectangles in the audited dataset; items test reasoning, not fire-code compliance; severity weights are judgment; difficulty is calibrated on today's models and will drift; Tier-2 knobs (poster degradation, Hindi/Tamil labels, two floors) are unaudited and demo-only.

## Status and assumptions

This README summarises the spec package; numbers on the Validity Card are produced by `make report` and are **not** claimed here until the build is frozen and audited. Model identifiers, prices and credit limits are filled in `configs/models.yaml` after the Day-1 dashboard check.
