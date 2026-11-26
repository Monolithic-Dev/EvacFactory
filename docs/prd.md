# PRD: EvacFactory

**Hackathon:** Innodata AI Hackathon, Track 2 (Visual Task Factory) · **Time box:** Mon 23 Nov → submit Fri 4 Dec 2026 (deadline Sun 6 Dec; Sat 5 Dec buffer) · **Team:** unconstrained skills, organised as squads `SQ1…SQ10` (see `roadmap.md`).

## 1. Problem, in plain language

Frontier multimodal models are sold as able to "see" diagrams, yet there are few trustworthy, hard-to-shortcut tests of that ability in settings where a wrong answer hurts. The hackathon asks for a **factory** that generates synthetic images, questions and answers that are verifiably correct *without the model under test*, then measures how advanced models do.

**Our answer:** a seeded factory that draws **hazard-aware evacuation floor plans**, asks evacuation questions (nearest exit, wheelchair route, cut-off rooms…), computes the gold answer from the data that drew the picture, **proves** each item valid, and then measures where models fail, why (misreading vs misreasoning), and what the failure would cost.

## 2. Goals and non-goals

**Goals**
1. A reusable, one-command pipeline: `seed + knobs → scenes → images → questions → gold answers → verified items`.
2. Every shipped item carries machine-checkable proof of validity (two independent oracles, visibility, legibility, shortcut tests, twins, human audit).
3. Wide variation in *reasoning* (12 skills, 2 personas, hazards, scale, orientation, abstention), not wording.
4. An evaluation harness for ≥3 multimodal models with strict JSON answers, caching and a budget guard.
5. Findings that explain why errors matter (consequence-weighted scoring, failure attribution).
6. A demo where scoring visibly separates right from wrong, plus an offline replay mode.
7. A thin second family (`gauge`) proving the engine is reusable.

**Non-goals**
- Training or fine-tuning any model.
- Certifying fire-code compliance or giving real safety advice.
- Real building plans, CAD/IFC import, or photographs of real buildings.
- A polished production web product, user accounts, or multi-tenant hosting.
- Multi-floor plans, non-convex rooms, and perspective/glare "poster" images in the **audited** dataset (they are Tier-2, demo-only, labelled unaudited).

## 3. Personas

| ID | Persona | Needs |
|---|---|---|
| P1 | **Judge** (Innodata evaluation/data expert) | Trust the labels in minutes; run it without keys; see discrimination between models |
| P2 | **Evaluation engineer** (future user) | Reusable plugin engine, hold-out seeds, cost per validated item |
| P3 | **Teammate/maintainer** | Clear contracts, deterministic builds, fast CI |
| P4 | **Reader of findings** (lab researcher, safety lead) | Which skills fail, why, and what it would cost in a real emergency |

## 4. User stories

- **US-01** As P1, I run `make verify SEED=7 N=50` with no API keys and see every gate pass or fail, so I can trust the dataset.
- **US-02** As P1, I flip one door in the demo and watch the correct answer change, so I see that scoring tracks the picture.
- **US-03** As P1, I open the Validity Card and find oracle agreement, baselines vs chance, human audit bound and yield funnel on one page.
- **US-04** As P2, I add a new image family by implementing the `Plugin` interface and passing the conformance suite.
- **US-05** As P2, I regenerate the same dataset from `(seed, config, commit)` and get byte-identical hashes.
- **US-06** As P3, I find every name (skills, gates, fields, commands) in one registry and never guess.
- **US-07** As P4, I see per-skill, per-band accuracy with intervals, and a consequence-weighted safety score.
- **US-08** As P1, I run the demo offline (`make demo`) with cached model answers.

## 5. Functional requirements (numbered, testable)

**Generation**
- **FR-01** `build` is deterministic: same `(base_seed, config, commit)` ⇒ byte-identical `scenes.jsonl` and identical image SHA-256s.
- **FR-02** Every `SceneSpec` passes `G01_schema` (rooms tile the footprint without overlap; every door lies on a shared wall segment; labels unique; ≥1 exit; start marker inside a non-hazard room).
- **FR-03** Knobs and ranges exactly as in `generator-spec.md` §3; out-of-range values raise `invalid_knob`.
- **FR-04** Renderer emits presentation PNG (`cad` in Tier 0; `blueprint`, `sketch` in Tier 1), ID-buffer PNG (by `verify/oracle2`, not by the renderer), `render_meta` JSON, and an evidence overlay PNG.
- **FR-05** Every image contains a legend, a scale bar and a north arrow; the legend lists exactly the symbol types present.

**Questions and answers**
- **FR-06** Skills `sk01…sk12` implemented per `question-oracle-spec.md`; Tier 0 = `sk01, sk02, sk04, sk06, sk07`.
- **FR-07** Each `Item` carries gold answer (Oracle 1), evidence element ids, severity rule id, shortcut fields, and difficulty.
- **FR-08** Variants `orig, flip, dist, abl, abl_ctrl` are produced per group where supported; unsupported variants are recorded in `variants_missing`.

**Verification**
- **FR-09** Oracle 2 derives the answer from the ID-buffer with code that does not import Oracle 1 or the renderer (enforced by import-linter).
- **FR-10** Gates `G01…G12` run; each rejection is logged with a reason code in `rejections.jsonl`.
- **FR-11** Baselines `B01…B08` computed and reported against chance.
- **FR-12** `verify` re-runs all gates and hash checks offline; non-zero exit code on any failure.
- **FR-13** `audit-sample` and `audit-score` produce accuracy, kappa, defect count and the exact 95% upper bound on the defect rate.

**Evaluation**
- **FR-14** `eval` runs ≥3 models through adapters with strict JSON, SQLite cache, resume and `--max-usd` guard.
- **FR-15** `probe` runs the graph-extraction probe and scores edge-set F1.
- **FR-16** Scoring yields `correct`, `score_value`, `severity`, `failure_modes`, `abstained`.
- **FR-17** `analyze` produces every table and figure named in `analysis-plan.md`; `card` writes `VALIDITY_CARD.md` and `validity_card.json`.

**Demo and platform**
- **FR-18** Web demo supports: generate, ask a model, score (green/red), evidence overlay, door flip, persona switch, proof panel, results heatmap, Validity Card; `live` and `replay` modes.
- **FR-19** `export-replay` creates a static bundle that runs with no backend and no network.
- **FR-20** `docker run` and `make demo` work from a clean machine; CI runs lint, tests, smoke `verify`, secret scan.
- **FR-21** The `gauge` plugin passes the conformance suite (`tests/conformance/`); Oracle 2 for gauge is implemented if time permits, otherwise the card shows `oracle2_status: "not_implemented"` for that family.

## 6. Non-functional requirements

| ID | Requirement | Target |
|---|---|---|
| NFR-01 | Determinism | Same inputs ⇒ same hashes (FR-01) |
| NFR-02 | Generation speed | ≤1.5 s per scene incl. render (1280 px, laptop CPU); 400-scene build ≤30 min on 8 cores with twins |
| NFR-03 | Oracle 2 speed | ≤0.5 s per item |
| NFR-04 | Offline operation | Build, verify, demo (replay) need no network or keys |
| NFR-05 | Cost safety | Hard `--max-usd` guard; estimate printed before every `eval` |
| NFR-06 | Portability | Linux x86-64 Docker image is the reference; macOS for development |
| NFR-07 | Security baseline | No secrets in repo or history; ID regex validation in API; no `eval()` on model output |
| NFR-08 | Accessibility | Demo uses icons and text in addition to colour; keyboard operable |
| NFR-09 | Documentation | Every CLI command has `--help`; every file in `docs/` stands alone |

## 7. Scope

- **MVP (Tier 0, freeze Sun 30 Nov):** generator, `cad` renderer, both oracles, skills `sk01 sk02 sk04 sk06 sk07`, gates G01–G09 and G12, baselines B01–B04 and B08, harness with 3 models, basic demo, one-command repro, draft Validity Card.
- **Stretch (Tier 1, freeze Wed 2 Dec; generator code freeze Tue 1 Dec evening):** skills `sk03 sk05 sk08 sk09 sk10 sk11 sk12`, variants `flip dist abl abl_ctrl`, G10–G11, B05–B07, human audit, analysis, replay mode, `gauge` plugin, `blueprint`/`sketch` styles, degradation levels 1–2.
- **Demo-only (Tier 2, default off in audited data):** degradation 3 (`poster`), Hindi/Tamil labels, two-floor plans, non-convex rooms.
- **Out of scope:** everything under Non-goals.

## 8. Success metrics (targets, not results)

| Metric | Target |
|---|---|
| Oracle 2 agreement after gates | Reported honestly; kill criterion if <95% on Day 6 |
| Human audit | ≥120 stratified items on the frozen commit; 0 defects ⇒ 95% upper bound ≈2.5% |
| Blind / image-swap / learned-shortcut baselines | Within noise of chance per skill |
| Heuristic `B03_euclid_nearest` on adversarial stratum | Well below model accuracy |
| Difficulty discrimination | Best model clearly below human on the hard band (pilot Fri 27 Nov) |
| Judge quickstart | `make verify` and `make demo` succeed from a clean clone in ≤10 minutes |
| Submission | On Hack2skill by Fri 4 Dec |

## 9. Assumptions and open questions

- The five rubric weights apply to Track 2; the Track 2 criterion wording was not visible.
- API keys in code and manual output fixes are disallowed.
- Target models and build-phase credits are unknown until the dashboard check (Day 1); `configs/models.yaml` is filled afterwards.
- Judges may run the code themselves; hence offline `verify` and `demo`.
- Open: whether finalist travel is covered; whether a recorded demo is acceptable (assumed yes as a fallback only).
