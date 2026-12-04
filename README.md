# EvacFactory

Seeded visual task factory for hazard-aware evacuation floor plans and multimodal model evaluation — with dual independent oracles, 12 verification gates, metamorphic twins, an interactive Exam Hall demo, and a second plugin family (`gauge`).

## Judge Quickstart (No API Keys Required)

```bash
# 1. Start the offline replay demo at http://localhost:8000
make demo

# 2. Generate, verify, and check gates + Oracle 1/2 agreement on 50 fresh scenes
make verify SEED=7 N=50
```

Or via Docker:

```bash
docker build -t evac-factory:1.0.0 .
docker run --rm -p 8000:8000 evac-factory:1.0.0 make demo
docker run --rm evac-factory:1.0.0 make verify SEED=7 N=50
```

## Key Features

- **Dual Independent Oracles:** Graph solver (`Oracle 1`) cross-checked against a pixel/ID-buffer solver (`Oracle 2`, isolated via `import-linter` contract `oracle2-independence`).
- **12 Verification Gates (`G01`–`G12`):** Schema, preconditions, margins, ID-buffer visibility, OCR legibility, Oracle 1/2 agreement, minimum stroke, clutter overlap, structural deduplication, lexical-leak permutation test, twin validity, and determinism.
- **Metamorphic Twins & GVS:** `orig`, `flip` (local door/hazard flip), `dist` (irrelevant distractor), `abl` (occluded evidence expecting `Cannot be determined`), and `abl_ctrl`.
- **Interactive Demo App:** FastAPI (`/api/v1/*`) + React/TypeScript/Tailwind Exam Hall with live/replay/static modes, door-flip hitboxes, persona toggles, Proof panel, Variants tab, Results heatmap, and Validity Card.
- **Plugin Reuse:** Second family (`gauge` dial panels, `gk01`–`gk06`) sharing the `Plugin` protocol and `tests/conformance/test_plugin_conformance.py`.

## Validity Card Summary

The [Tier 1 pilot](reports/pilot/README.md) records a separate manifest-backed build with verified counterfactual groups, local baselines, and a prepared audit sample.

<!-- CARD_NUMBERS_START -->
| Metric | Value |
|---|---|
| Validated items | 24 |
| Oracle 2 agreement | 100.0% |
| Complete quartets / triples | 0 / 0 |
| Human audit (n / defects / 95% UB) | 0 / 0 / 1.0000 |
| Second family (`gauge`) | 0 items (conformance: True) |
<!-- CARD_NUMBERS_END -->

## Pre-registration

- `ANALYSIS_PLAN.md` commit: `a66fc1af558456c4a37f0b5c6b4cf270a76a57f5`

## Second Family (`gauge`)

`src/evacfactory/families/gauge/` implements a second family (`gauge`, dial panels with 6 skills `gk01`–`gk06`) via `src/evacfactory/core/plugin.py`. See `src/evacfactory/families/_template/README.md` for the 6-step guide and `tests/conformance/test_plugin_conformance.py` for the shared conformance suite.

## Documentation & Limitations

- Architecture & API: [docs/architecture.md](docs/architecture.md), [docs/api-spec.md](docs/api-spec.md), [docs/data-model.md](docs/data-model.md)
- Generator & Oracles: [docs/generator-spec.md](docs/generator-spec.md), [docs/question-oracle-spec.md](docs/question-oracle-spec.md), [docs/validation-gates.md](docs/validation-gates.md)
- Analysis & Pitch: [ANALYSIS_PLAN.md](ANALYSIS_PLAN.md), [docs/pitch.md](docs/pitch.md), [VALIDITY_CARD.md](VALIDITY_CARD.md)
- Honest Limitations & Known Issues: [LIMITATIONS.md](LIMITATIONS.md), [docs/known-issues.md](docs/known-issues.md), [THIRD_PARTY.md](THIRD_PARTY.md)
