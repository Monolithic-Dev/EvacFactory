# Roadmap

**Real time box:** Mon 23 Nov → submit **Fri 4 Dec 2026** (12 build days; Sat 5 Dec buffer; deadline Sun 6 Dec). Judging 7–14 Dec; Top 10 on 15 Dec; mentor session 16 Dec; Demo Day **Sun 20 Dec**, New Delhi.

## 1. Rules of engagement

- **Tiers have freeze dates; unfinished work is cut, not carried.** Cut order (first to go): Tier-2 knobs → `gauge` Oracle 2 → `sketch` style → `sk09`/`sk08` → `blueprint` style → `sk12`.
- **Contracts first:** schemas (`SceneSpec`, `Item`, `GateResult`, `Plugin`, `ModelAdapter`) are drafted Day 1, used in the walking skeleton on Day 2, **frozen v1.0 on Fri 27 Nov** after the pilot (`data-model.md` §8).
- **Independence:** SQ3 and SQ4 authors are different people; SQ4 never reads SQ3's oracle code (CI import-linter enforces it).
- **Nightly build must stay green** (`distribution.md` §4). Two red nights in a row pause new features.
- **Generator code freeze Tue 1 Dec evening** (tag `audit-freeze`); any later generator change forces a re-audit.

## 2. Squads and ownership

| Squad | Owns (folder) | Main deliverables |
|---|---|---|
| **SQ1 Generator** | `families/evac/{knobs,scene,archetypes,layout,doors,hazards,labels,markers,difficulty}.py` | `SceneSpec`, archetypes, knobs, determinism |
| **SQ2 Rendering** | `families/evac/render/` | `cad` renderer, symbols, overlays, `blueprint`/`sketch`, degradation 1–2, `render_meta` |
| **SQ3 Questions & Oracle 1** | `families/evac/{questions,oracle,twins,edits,sampler}.py` | Skills `sk01…sk12`, possible-worlds, verifier, twins, faulty worlds |
| **SQ4 Verification** | `verify/{oracle2,gates,baselines,audit}` | ID-buffer, Oracle 2, gates G01–G12, baselines, audit tooling |
| **SQ5 Harness** | `harness/` | Adapters, runner, cache, budget, scoring, probe |
| **SQ6 Statistics** | `analysis/`, `ANALYSIS_PLAN.md` | Plan, stats, attribution, shortcut audit, figures, Validity Card |
| **SQ7 Demo** | `api/`, `web/` | FastAPI, React app, replay export |
| **SQ8 Platform & docs** | `cli.py`, `Makefile`, `Dockerfile`, CI, `docs/`, `README.md` | CLI, CI, Docker, clean-room, secret scan, submission package |
| **SQ9 Reuse proof** | `families/gauge/`, `families/_template/`, `tests/conformance/` | Gauge plugin, conformance suite |
| **SQ10 Red team** (1–2 people) | `tests/fuzz/`, reports | Break validity: shortcuts, ambiguous items, crashes; veto on "validated" claims |

## 3. Day-by-day plan

| Day | Date | Goals | Exit criteria (must be true to move on) |
|---|---|---|---|
| D1 | Mon 23 Nov | Register; dashboard check (Track 1 repo status, build-phase model access, rules); repo + CI + Docker skeleton; schemas v0.9; first spikes (SQ1 partitioner, SQ2 renderer v0, SQ3 oracle on a toy graph) | Repo builds in CI; schemas reviewed; dashboard answers recorded in `docs/rules.md` |
| D2 | Tue 24 Nov | **Walking skeleton:** seed → scene → image → one question (`sk02`) → Oracle 1 → one model call → score. **Track decision locked** (rule in the v3 plan). | One command prints a scored item end to end |
| D3 | Wed 25 Nov | `sk01, sk02, sk04, sk06, sk07`; archetypes `double_loaded`, `cross`; `cad` renderer symbols; adapters for 3 models + open-weight; ID-buffer v0 | Tier-0 skills produce items; harness runs 20 items |
| D4 | Thu 26 Nov | `ring` archetype; clutter, labels; runner/cache/budget; Oracle 2 extraction on rooms/doors; gates G01–G04, G07; audit protocol drafted | Oracle 2 agrees on ≥90% of a 100-item smoke set |
| **D5** | **Fri 27 Nov** | **Pilot:** 150 items on one cheap + one open-weight model; check difficulty; saturation decision; backup-family trigger; **freeze `SceneSpec`/`Item` v1.0** | Pilot report in `reports/pilot.md` with accuracy by band; decision recorded |
| D6 | Sat 28 Nov | Oracle 2 complete (incl. flags, persona); knob tuning from pilot; `gauge` plugin started; G05 OCR tuned on 200 items | **Kill check:** Oracle 2 agreement ≥95% or stop adding skills and fix |
| D7 | Sun 29 Nov | G05, G06, G08, G09, G12; baselines B01–B08 (learned baselines train on a separate build: `make generate SEED=5001 N=2000`); learned-shortcut audit; first full build at small scale | `make verify SEED=1 N=50` passes |
| D8 | Mon 30 Nov | **Tier 0 freeze.** First cost-controlled benchmark run; demo app v0 (generate/ask/score) | Tier-0 demo works end to end |
| D9 | Tue 1 Dec | Remaining skills (`sk03,05,08,09,10,11,12`); twins + G10, G11; **generator code freeze (evening, tag `audit-freeze`)**; commit `ANALYSIS_PLAN.md` | Freeze tag pushed; plan hash in README |
| D10 | Wed 2 Dec | **Human audit** (120 items, 3 auditors + adjudicator) on the frozen build; **final model runs** (main, prompts, noise, probe, B01/B02); **Tier 1 freeze** | Audit summary written; runs complete |
| D11 | Thu 3 Dec | Analysis; figures; Validity Card; README; demo polish and replay export; gauge plugin conformance; clean-room install | `make report` reproduces the card; clean-room test green |
| D12 | Fri 4 Dec | Secret scan; backup video; pre-demo smoke; final checklist; **submit** (tag `v1.0.0-submission`) | Submission confirmation saved |
| D13 | Sat 5 Dec | Buffer: fixes only (freeze rule applies) | – |
| — | 7–14 Dec | Judging: stay reachable; no code changes | – |
| — | 15 Dec | If Top 10: start finalist prep | – |
| — | 16–19 Dec | Mentor session; pitch rehearsal ×3; offline demo build; Q&A drill (`ux-flows.md` §7) | – |
| — | 20 Dec | Demo Day | – |

## 4. MVP milestone ("done enough to demo", precisely)

On Mon 30 Nov a stranger can: run `make demo`; see a plan; read a wheelchair question; ask a model (or replay); see ✓/✗ with the true route overlay; run `make verify SEED=7 N=50` and see G01–G09 and G12 pass. Tier-0 skills (`sk01, sk02, sk04, sk06, sk07`), both oracles, baselines B01–B04, B08, and a draft Validity Card exist.

## 5. Stretch goals, ranked by payoff ÷ effort

| Rank | Goal | Effort | Payoff |
|---|---|---|---|
| 1 | Variants `flip`, `dist` (+ G11) | M | Very high (anti-shortcut proof, demo gotcha) |
| 2 | Human audit with defect bound | M | Very high (Validity) |
| 3 | `abl`/`abl_ctrl` + possible-worlds | M | High (abstention findings) |
| 4 | Graph-extraction probe | S | High (perception vs reasoning) |
| 5 | `gauge` plugin | M | High (reusability) |
| 6 | `sk03, sk05, sk10, sk11, sk12` | M | Medium–high (variation) |
| 7 | `blueprint`, `sketch` styles; degradation 1–2 | S–M | Medium (robustness) |
| 8 | `sk08, sk09` | S | Medium |
| 9 | Tier-2: Hindi/Tamil labels, poster, two floors | L | Low–medium; demo-only, unaudited |

## 6. Demo script (about 4 minutes; details in `ux-flows.md`)

1. **Hook (20 s):** "Would you trust an AI to pick your parent's exit?" with a hotel plan on screen.
2. **Generate live (20 s):** seed + difficulty; a fresh plan appears. Why first: shows it is a factory, not a fixed dataset.
3. **Ask and score (40 s):** green or red verdict with the true-route overlay. Why: instant, visual proof that scoring separates right from wrong.
4. **Door flip (40 s):** block one door; the correct answer changes; ask again. Why: shows the test tracks the picture and catches shortcuts.
5. **Persona switch (30 s):** wheelchair rules; the correct exit changes. Why: variation of reasoning and the human stakes.
6. **Proof panel (30 s):** oracles agree, evidence visible, baselines at chance, human audit bound. Why: answers "can I trust this?" before it is asked.
7. **Findings + Validity Card (40 s):** three headline results with intervals. Close: "`make verify` on any seed, no API key needed."

## 7. Post-hackathon roadmap (three more months)

1. **Month 1:** publish the generator as a package and the dataset with a datasheet; add multi-floor plans and non-convex rooms with a visibility-graph router; native-speaker-reviewed Hindi/Tamil labels audited properly.
2. **Month 2:** add families (P&ID-style process diagrams; pill-organiser adherence) through the plugin interface; calibrate difficulty automatically from model results with a held-out judge model; add a review UI for audits.
3. **Month 3:** a small real-plan validation set (public-domain drawings, expert-labelled) to measure the synthetic-to-real gap; sharded cloud builds; continuous leaderboard of new models; contamination monitoring.

## 8. Assumptions

- 12 build days with ~10 squads; if fewer people are available, merge SQ9 into SQ4 and SQ10 into SQ8 and drop the `gauge` plugin first.
- The Day-5 pilot decides whether to pivot the *family* within Track 2; a pivot adds ~4–5 days of generator/renderer/oracle work for the new family on the shared core.
- Dates: all freezes align with `prd.md` §7.
