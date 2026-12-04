# Innodata AI Hackathon 2026 — Challenge 02: Visual Task Factory

**Project:** EvacFactory  
**Track:** Challenge 02 — Visual Task Factory  
**Goal:** Generate seeded, hazard-aware evacuation floor plans (plus a second `gauge` dial-panel family), prove every ground-truth answer with two independent oracles, and reveal where multimodal AI genuinely reasons versus where it relies on visual/text shortcuts.

---

## Alignment with Evaluation Criteria

### 1. Working Implementation (25%)
- **End-to-End Pipeline:** `src/evacfactory/pipeline.py` builds seeded scenes, renders PNGs, ID-buffers and overlays, runs the evacuation verification gates, and writes `items.jsonl`, `scenes.jsonl`, and `MANIFEST.json`.
- **Interactive Evaluation Web App:** FastAPI backend (`src/evacfactory/api/`) + React/TypeScript/Tailwind UI (`web/`) featuring:
  - **Exam Hall**: Seeded generation, `←/→` sample browser, interactive zoom (`100%–150%`), overlay toggle, clickable & keyboard-accessible door-flip counterfactuals, `Ask Model`, and **Model Arena (`Compare All`)** comparing active items against `flip` twins.
  - **Results & Diagnostics**: Skill × Difficulty Band heatmap with 95% Wilson CIs, **Where Multimodal AI Succeeds vs. Struggles** breakdown, and Recharts GVS/Flip/Distractor/Ablation charts.
  - **Validity Card**: Structured audit metrics, Oracle 2 agreement progress bar, Clopper-Pearson 95% upper bound, second-family conformance, and copyable reproducibility commands.

### 2. Accuracy & Validation (25%)
- **Dual Independent Oracles:**
  - `Oracle 1` (`src/evacfactory/families/evac/oracle/graph.py`): Graph shortest-path & constraint solver over `SceneSpec`.
  - `Oracle 2` (`src/evacfactory/verify/oracle2/`): Separate geometric solver that reconstructs structure from the saved ID-buffer and flags, using render geometry and scene labels. The `oracle2-independence` import contract isolates it from the graph oracle. Gauge has an SVD angle estimator and currently uses Oracle 1 for its task answers.
- **12 Quality Gates (`G01`–`G12`):** Schema, connectivity, margin, ID-buffer visibility (`min_visibility`), OCR legibility, `O1 == O2` agreement, minimum stroke width, clutter overlap, structural deduplication, lexical-leak permutation test, twin validity, and determinism.
- **Shortcut diagnostics:** The [Tier 1 pilot](reports/pilot/README.md) reports observed straight-line, majority-class, and random baseline scores. The other baseline tools support further investigation of shortcut behavior.

### 3. Meaningful Variation (20%)
- **12 Reasoning Skills (`sk01`–`sk12`):** Reachability, Nearest Exit, Shortest Distance, Cut-off Set, Bottleneck Door, Persona-Restricted Route (`default` vs. `wheelchair`), Hazard Route, Orientation, Legend Count, Counterfactual Flip, 2nd Nearest Exit, and Route Verification.
- **Candidate variants:** `orig`, `flip` (local edit), `dist` (irrelevant distractor), `abl` (critical evidence removed), and `abl_ctrl` (non-critical control). Each accepted variant must pass its gates. The recorded pilot has four complete three-variant groups and zero complete five-variant groups.
- **3 Difficulty Bands & 3 Render Styles:** `easy`, `medium`, `hard` across `CAD`, `Blueprint`, and `Sketch` styles.
- **Second Independent Plugin Family (`gauge`):** `src/evacfactory/families/gauge/` implements dial-panel visual tasks (`gk01`–`gk06`) conforming to the shared `Plugin` protocol (`tests/conformance/test_plugin_conformance.py`).

### 4. Originality & Engineering (15%)
- **Grounded Validity Score (GVS):** Penalizes models that answer `orig` correctly via shortcuts but collapse on counterfactual `flip` twins or fail to abstain on `abl` items.
- **Counterfactual Live/Replay Door Flips:** Judges can click any door directly on the rendered floor plan (or press `Enter` on a focused door hitbox) to flip it and watch the Dual-Oracle gold answer recompute live.
- **Strict Quality Tooling:** `ruff`, `mypy`, `lint-imports` architectural boundary checks, `scripts/check_docs_sync.py`, and 192+ `pytest` tests.

### 5. Practical Impact & Clarity (15%)
- **Zero-Key Judge Quickstart:**
  ```powershell
  # 1. Start the interactive demo at http://localhost:8000 (replay mode, no API key needed)
  uv run evacfactory serve --build data/samples --mode replay --port 8000

  # 2. Verify gates and Dual-Oracle agreement on fresh scenes
  uv run evacfactory build --seed 7 --n 8 --tier 1 --out data/builds/judge-t1
  uv run evacfactory verify --build data/builds/judge-t1 --strict
  ```
- **Honest Scope & Documentation:** Full architecture, API specs, pre-registered `ANALYSIS_PLAN.md`, `VALIDITY_CARD.md`, and `LIMITATIONS.md` included.
