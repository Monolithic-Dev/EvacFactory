# EvacFactory

![EvacFactory banner with a schematic floor plan and highlighted route](docs/images/evacfactory-banner.webp)

**A reproducible benchmark for visual reasoning on synthetic evacuation floor plans.** Generate seeded scenes, verify answers against graph and pixel evidence, and measure whether a model changes its answer when the diagram changes.

Innodata AI Hackathon 2026 · Challenge 02 · [Monolithic-Dev](https://github.com/Monolithic-Dev)

[Quickstart](#quickstart) · [Platform](#platform) · [Architecture](#architecture) · [Benchmark evidence](#benchmark-evidence) · [Development](#development)

[CI runs](https://github.com/Monolithic-Dev/innodata-ai-hack/actions/workflows/ci.yml) · [Pilot report](reports/pilot/README.md) · [API reference](docs/api-spec.md) · [MIT license](LICENSE)

## Why EvacFactory

A model can pick the right exit without following a usable route. To check whether its answer depends on the diagram, EvacFactory can block a door, add an irrelevant distractor, or hide decisive evidence while keeping the question fixed. The resulting group lets an evaluator measure individual accuracy and consistency under controlled changes.

| Workflow | What you can inspect |
| --- | --- |
| **Generate** | Seeded layouts, blocked doors, hazards, evacuee personas, and difficulty bands. Floor plans render in CAD, blueprint, or sketch style. |
| **Verify** | Graph-based gold answers, independently reconstructed pixel-based checks, visibility, OCR, rejection reasons, and file hashes. |
| **Evaluate** | Whole-group sampling, prompt variants, model responses, scored answers, diagnostic baselines, and group-level consistency. |
| **Replay** | Floor plans, model recordings, overlays, door edits, and validity evidence in a browser without provider credentials. |

## Quickstart

### Run the demo with Docker

From the repository root:

```sh
docker build -t evacfactory .
docker run --rm -p 127.0.0.1:8000:8000 evacfactory make demo
```

Open [Exam Hall](http://127.0.0.1:8000) or [interactive API documentation](http://127.0.0.1:8000/api/docs). The default demo loads the checked-in recordings from [data/samples](data/samples/README.md).

Generate and strictly verify a fresh Tier 0 dataset with Docker networking disabled:

```sh
docker run --rm --network none evacfactory make verify SEED=7 N=50
```

The image includes Tesseract. Locally installed builds record the OCR check as skipped when Tesseract is unavailable.

### Run locally

Use Python 3.11 or newer, uv, and Node.js 22. Run these commands from the repository root on Windows, macOS, or Linux:

```sh
uv sync --frozen --extra dev
npm --prefix web ci
npm --prefix web run build
uv run --frozen --extra dev evacfactory serve --build data/samples --mode replay --host 127.0.0.1 --port 8000
```

To generate and check a Tier 1 build, choose a fresh output directory:

```sh
uv run evacfactory build --family evac --seed 7 --n 8 --tier 1 --out data/builds/example-t1
uv run evacfactory verify --build data/builds/example-t1 --strict
```

The checked-in replay samples are packaged for the demo. Use a generated build with a manifest when running `verify`.

## Platform

![EvacFactory Exam Hall showing a synthetic floor plan, question, and evidence controls](docs/images/exam-hall.png)

- **Exam Hall** opens a seeded or recorded scene. Switch skills and personas, inspect the evidence overlay, try a door flip, or score an answer manually. Model responses are labeled by source when available.
- **Results** shows scored runs, skill-by-difficulty accuracy with intervals, group consistency, and failure diagnostics. This page uses the reports configured for the served build.
- **Validity Card** shows oracle agreement, group coverage, human audit status, and plugin coverage. The Architecture page includes the gauge demonstration.

<table>
  <tr>
    <td width="50%" valign="top"><strong>Results</strong><br><a href="docs/images/results.png"><img src="docs/images/results.png" alt="Pilot model results with accuracy heatmap and consistency metrics"></a></td>
    <td width="50%" valign="top"><strong>Validity Card</strong><br><a href="docs/images/validity-card.png"><img src="docs/images/validity-card.png" alt="Pilot validity card showing oracle agreement, group counts, and audit status"></a></td>
  </tr>
</table>

*Screenshots show the recorded Tier 1 pilot served with its matching reports. The default quickstart uses the smaller bundled replay set.*

| Mode | Behavior |
| --- | --- |
| `replay` | FastAPI serves a build and recorded responses. Local geometry edits can run without contacting a model provider. |
| `live` | FastAPI can generate new scenes and request inference through configured providers. |
| Static export | The browser consumes exported replay files. Available responses and edits depend on the exported bundle. |

## Architecture

```mermaid
flowchart TD
    Config["Seed, family, tier, difficulty"] --> Plugin["Task-family plugin"]
    Plugin --> Scene["Scene specification"]
    Scene --> Questions["Question and candidate variants"]
    Scene --> Render["Renderer"]
    Questions --> O1["Oracle 1 · scene graph"]
    Render --> Assets["PNG, render metadata, ID-buffer and flags"]
    Assets --> O2["Evac Oracle 2 · pixel reconstruction"]
    O1 --> Gates["Verification gates"]
    O2 --> Gates
    Questions --> Gates
    Assets --> Gates
    Gates --> Build["Accepted items, rejection log and SHA-256 manifest"]
    Build --> Harness["Evaluation harness"]
    Harness --> Models["Provider adapters or recorded responses"]
    Models --> Scoring["Parser and scorer"]
    Scoring --> Reports["Parquet scores, analysis and Validity Card"]
    Build --> API["FastAPI and static replay export"]
    Reports --> API
    API --> Web["React Exam Hall and Results"]
```

The Evac generator produces a scene with rooms, doors, exits, hazards, and markers. Oracle 1 answers against the scene graph. Oracle 2 reconstructs geometry from the saved ID-buffer and flags with render metadata and scene element identifiers. The import contract enforces separation from the graph oracle. Item and build gates check schema, preconditions, margins, visibility, OCR, oracle agreement, stroke width, balance, deduplication, lexical leakage, twin validity, and determinism.

The shared [plugin interface](src/evacfactory/core/plugin.py) defines the contract for scene sampling, rendering, skills, and answer verification. The [Gauge plugin](src/evacfactory/families/gauge/README.md) implements six dial-panel skills, generation, rendering, Oracle 1, and harness scoring. Its SVD angle estimator is available and complete Oracle 2 task answering is pending.

| Output | Contents |
| --- | --- |
| `build_config.json`, `MANIFEST.json` | Build configuration, artifact paths, and SHA-256 hashes. |
| `scenes.jsonl`, `items.jsonl`, `items.index.json` | Scene specifications, accepted questions, and item lookup. |
| `images/`, `idbuf/`, `render_meta/`, `overlays/` | Presentation renders, pixel evidence and flags, metadata, and evidence overlays. |
| `rejections.jsonl`, `gates/summary.json` | Rejected candidates and gate outcomes. |
| `data/runs/<run-id>/` | Run configuration, response records, Parquet scores, and run totals. |

## Benchmark design

The evacuation skill registry covers reachability, nearest and second-nearest exits, walking distance, cut-off sets, bottleneck doors, persona-restricted routes, hazard-aware routes, orientation, legend counting, counterfactuals, and route verification. Skill availability in a validated build depends on the tier, scene preconditions, and gate results.

| Variant | What it tests |
| --- | --- |
| `orig` | Answer the question on the original diagram. |
| `flip` | Revise the answer after a local change affects the gold answer. |
| `dist` | Preserve the answer when an irrelevant feature changes. |
| `abl` | Abstain when decisive evidence is hidden. |
| `abl_ctrl` | Preserve the answer when non-decisive evidence is hidden. |

A group shares one `group_id`. **Grounded Validity Score (GVS)** measures the share of complete eligible groups in which the model answers every scored variant correctly. Three-variant and five-variant coverage are reported separately. Provider errors and format failures are tracked separately; the analysis plan counts format failures as incorrect. See the [pre-registered analysis plan](ANALYSIS_PLAN.md) and [evaluation harness specification](docs/evaluation-harness.md).

```mermaid
sequenceDiagram
    participant B as Verified build
    participant H as Evaluation harness
    participant M as Model adapter
    participant R as Run artifacts
    B->>H: Items grouped by group_id
    H->>R: Record selected items and run configuration
    loop Each selected item
        H->>M: Prompt and image
        M-->>H: Raw response or provider error
        H->>R: Save response and score when eligible
    end
    R-->>H: Read saved responses on resume
```

## Benchmark evidence

| Record | Outcome |
| --- | --- |
| **Offline qualification** | The 200-scene Linux Docker request produced 195 scenes and 653 accepted items. Strict verification passed with Tesseract enabled and networking disabled. |
| **Recorded Tier 1 pilot** | Eight scenes, 65 accepted items, 65/65 Oracle 2 agreement, four complete three-variant groups, and zero complete five-variant groups. OCR was skipped on the Windows pilot host. |
| **Local SmolVLM primary prompt** | 65 responses and zero runtime errors. All 65 failed the required response format. |
| **Structured diagnostic** | 12 valid JSON responses and zero correct answers. This exploratory run changed the input ordering and constrained the output format. |
| **Independent audit** | A 20-item reviewer packet is prepared. Human adjudication is pending. |
| **Hosted inference** | The Anthropic attempt returned no scored responses because the account had insufficient credit. |

The Windows pilot and Linux offline qualification are separate builds. The pilot report links measured shortcut baselines, run hashes, and local reproduction instructions. [Pilot report](reports/pilot/README.md) · [Build evidence](reports/pilot/evidence.json) · [Local model provenance](reports/pilot/local-model.json)

<details>
<summary>Checked-in replay sample card</summary>

These figures describe the small replay fixture served by the default demo.

<!-- CARD_NUMBERS_START -->
| Metric | Value |
|---|---|
| Validated items | 24 |
| Oracle 2 agreement | 100.0% |
| Complete quartets / triples | 0 / 0 |
| Human audit (n / defects / 95% UB) | 0 / 0 / 1.0000 |
| Second family (`gauge`) | 0 items (conformance: True) |
<!-- CARD_NUMBERS_END -->

[Full sample validity card](VALIDITY_CARD.md)

</details>

## CLI and API

| Task | Entry point |
| --- | --- |
| Generate and verify datasets | `evacfactory build`, `evacfactory verify` |
| Run and investigate model evaluations | `evacfactory eval`, `evacfactory probe` |
| Generate figures, tables, and validity evidence | `evacfactory analyze`, `evacfactory card` |
| Prepare and score reviewer packets | `evacfactory audit-sample`, `evacfactory audit-score` |
| Package or serve a demonstration | `evacfactory export-replay`, `evacfactory serve` |

Use `uv run evacfactory <command> --help` for supported flags. Provider IDs and inference settings are defined in [configs/models.yaml](configs/models.yaml). Supply provider credentials through environment variables using [.env.example](.env.example) as a reference. Use `--dry-run` to inspect a live evaluation estimate before sending requests.

### Evaluate and report on a build

The first command previews the evaluation for up to 65 items, sampled in whole question groups. To run the evaluation, configure the provider credentials and remove `--dry-run`. Give each new run its own ID.

```sh
uv run evacfactory eval --build data/builds/example-t1 --models claude-haiku-4-5-20251001 --sample 65 --run-id example-eval --max-usd 1 --dry-run
```

Once a run has scored responses, generate the analysis and the matching Validity Card:

```sh
uv run evacfactory analyze --build data/builds/example-t1 --runs data/runs/example-eval --out data/builds/example-reports
uv run evacfactory card --build data/builds/example-t1 --runs data/runs/example-eval --out data/builds/example-reports/VALIDITY_CARD.md --reports data/builds/example-reports
```

### HTTP API

The API is versioned under `/api/v1`. Common endpoints include `GET /health`, `GET /items`, `GET /items/{item_id}/proof`, `POST /items/{item_id}/score`, `POST /edits`, `GET /results/summary`, and `GET /validity-card`. See the [API and CLI reference](docs/api-spec.md) for request and response details.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Backend and CLI | <img src="https://icon.icepanel.io/Technology/svg/Python.svg" width="20" alt="Python"> Python, <img src="https://icon.icepanel.io/Technology/svg/FastAPI.svg" width="20" alt="FastAPI"> FastAPI, Typer, Pydantic |
| Frontend | <img src="https://icon.icepanel.io/Technology/svg/React.svg" width="20" alt="React"> React, <img src="https://icon.icepanel.io/Technology/svg/TypeScript.svg" width="20" alt="TypeScript"> TypeScript, <img src="https://icon.icepanel.io/Technology/svg/Vite.js.svg" width="20" alt="Vite"> Vite, <img src="https://icon.icepanel.io/Technology/svg/Tailwind-CSS.svg" width="20" alt="Tailwind CSS"> Tailwind CSS |
| Generation and analysis | Pillow, NetworkX, Tesseract, <img src="https://icon.icepanel.io/Technology/svg/NumPy.svg" width="20" alt="NumPy"> NumPy, <img src="https://icon.icepanel.io/Technology/svg/Pandas.svg" width="20" alt="pandas"> pandas, DuckDB |
| Testing and packaging | <img src="https://icon.icepanel.io/Technology/svg/pytest.svg" width="20" alt="pytest"> pytest, Hypothesis, Playwright, <img src="https://icon.icepanel.io/Technology/svg/Docker.svg" width="20" alt="Docker"> Docker, <img src="https://icon.icepanel.io/Technology/svg/GitHub-Actions.svg" width="20" alt="GitHub Actions"> GitHub Actions |

Technology logos are sourced from [TechIcons](https://techicons.dev/).

## Development

```text
src/evacfactory/
  families/       Evac and Gauge generators, renderers, questions, and solvers
  verify/         Verification gates, pixel oracle, baselines, and audit tooling
  harness/        Model adapters, execution, replay, parsing, and scoring
  analysis/       Tables, figures, statistics, and validity reporting
  api/            FastAPI routes and static replay export
web/              React interface and Playwright tests
configs/          Model settings, prompt templates, and generator knobs
data/samples/     Checked-in replay fixtures
reports/pilot/    Recorded benchmark results and provenance
docs/             Specifications, diagrams, and development notes
tests/            Unit, property, integration, and conformance tests
```

Install the development dependencies and build the frontend before running the full Python suite:

```sh
uv sync --frozen --extra dev
npm --prefix web ci
npm --prefix web run build
uv run --frozen --extra dev pytest -n 2
```

Run `make lint` for Ruff, mypy, and the oracle import contract. With the replay demo running, install the Playwright Chromium browser from `web/` using `npx playwright install chromium`, then run `npm --prefix web run test:e2e` from the repository root. See [testing](docs/testing.md) and the [pull request template](.github/pull_request_template.md).

## Documentation

| Topic | Reference |
| --- | --- |
| Design and data contracts | [Architecture](docs/architecture.md) · [Data model](docs/data-model.md) · [API](docs/api-spec.md) |
| Generation and verification | [Generator](docs/generator-spec.md) · [Questions and oracles](docs/question-oracle-spec.md) · [Validation gates](docs/validation-gates.md) |
| Evaluation and review | [Evaluation harness](docs/evaluation-harness.md) · [Analysis plan](ANALYSIS_PLAN.md) · [Tier 1 pilot](reports/pilot/README.md) |
| Distribution and submission | [Distribution](docs/distribution.md) · [Submission overview](SUBMISSION.md) |
| Extending task families | [Plugin template](src/evacfactory/families/_template/README.md) · [Gauge](src/evacfactory/families/gauge/README.md) |

## Limitations and license

EvacFactory evaluates reasoning on synthetic diagrams. It is unsuitable for real evacuation planning or fire-code compliance. The measured pilot is small, critical-evidence ablation coverage remains incomplete, and Gauge’s second oracle is pending. See [limitations](LIMITATIONS.md) and [known issues](docs/known-issues.md).

The project is distributed under the [MIT License](LICENSE). See [third-party notices](THIRD_PARTY.md) for dependency and asset attribution.
