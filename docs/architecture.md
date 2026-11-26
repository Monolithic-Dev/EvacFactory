# Architecture: EvacFactory

## 1. Pattern and why

**A plugin-based, staged batch pipeline with a thin read-mostly API.** Each stage reads and writes plain files (JSONL, PNG, Parquet). Stages are pure functions of `(inputs, config, seed)`.

Why, given 13 days: (1) determinism and reproducibility are scored (Implementation 25%), and file-based stages make hashes trivial; (2) ten squads can work in parallel against frozen file schemas; (3) a `Plugin` boundary lets a second family (`gauge`) reuse gates, harness and analysis; (4) no database server or cloud dependency means judges can run it offline.

## 2. System diagram

```mermaid
flowchart LR
  CFG["configs/*.yaml + base_seed"] --> GEN
  subgraph FAM["families/evac (SQ1, SQ2, SQ3)"]
    GEN["layout, doors, hazards, labels -> SceneSpec"]
    QST["questions sk01..sk12 + Oracle 1 + possible-worlds"]
    TWN["twins: flip / dist / abl / abl_ctrl"]
    RND["renderer: cad/blueprint/sketch + degrade + overlay"]
    GEN --> QST --> TWN
    GEN --> RND
    TWN --> RND
  end
  subgraph VER["verify (SQ4, SQ10)"]
    IDB["numpy ID-buffer rasteriser"]
    O2["Oracle 2: pixels -> graph -> answer"]
    GATES["gates G01..G12"]
    BASE["baselines B01..B08"]
    IDB --> O2 --> GATES
    BASE --> GATES
  end
  RND --> IDB
  QST --> GATES
  GATES --> ITEMS["items.jsonl + rejections.jsonl + MANIFEST.json"]
  ITEMS --> HAR
  subgraph HAR["harness (SQ5)"]
    ADP["ModelAdapter: anthropic | openai | google | openai_compat"]
    RUN["runner + cache + budget guard + scoring"]
    ADP --- RUN
  end
  RUN --> RESP["runs/&lt;run_id&gt;/responses.jsonl + scores.parquet"]
  RESP --> ANA
  ITEMS --> ANA
  subgraph ANA["analysis (SQ6)"]
    STATS["stats, regression, attribution, shortcut audit"]
    CARD["VALIDITY_CARD.md / validity_card.json"]
  end
  ITEMS --> API
  RESP --> API
  subgraph API["API + demo (SQ7)"]
    FAST["FastAPI /api/v1"]
    WEB["React app (live | static replay)"]
    FAST --> WEB
  end
```

**Direction of data flow:** config → scene → (questions, render) → verification → items → harness → responses → analysis → card/demo. Nothing flows backwards except **rejections**, which feed the yield funnel.

## 3. Components

| Component | Path | Responsibility | Talks to |
|---|---|---|---|
| Core | `src/evacfactory/core/` | Pydantic schemas, RNG streams, hashing, IO, plugin protocol | everything |
| Evac family | `src/evacfactory/families/evac/` | Scene generation, rendering, questions, Oracle 1, twins | core |
| Gauge family | `src/evacfactory/families/gauge/` | Reuse-proof plugin | core |
| Verification | `src/evacfactory/verify/` | ID-buffer rasteriser, **Oracle 2**, gates, baselines, audit tooling | core, *reads* family outputs only through files and `render_meta` |
| Harness | `src/evacfactory/harness/` | Model adapters, prompts, runner, SQLite cache, scoring, probes, budget | core |
| Analysis | `src/evacfactory/analysis/` | Statistics, attribution, shortcut audit, figures, card | core, DuckDB |
| API | `src/evacfactory/api/` | FastAPI app, routes | core, families (live generation), harness (live ask) |
| Web | `web/` | React UI | API or static replay files |
| CLI | `src/evacfactory/cli.py` | Typer commands wrapping the above | all |

**Independence rule (enforced):** `verify/oracle2/**` must not import `families/evac/oracle/**`, `families/evac/render/**`, or `networkx`. CI runs `import-linter` with contracts in `pyproject.toml`. Oracle 1 uses `networkx`; Oracle 2 uses `numpy`, `scipy.ndimage`, `scipy.sparse.csgraph`.

## 4. Technology choices

| Choice | Reason |
|---|---|
| Python 3.11, `uv` lockfile | One language for generator, verification, harness, analysis; reproducible installs |
| `pydantic` v2 | Schema-first contracts shared by all squads; JSON Schema export |
| `numpy` + `shapely` | Geometry for generation; shapely only in `families/evac` |
| Pillow (2× supersampling) | Single dependency for rendering; text via RAQM layout for Indic (Tier 2) |
| `networkx` (Oracle 1) vs `scipy.sparse.csgraph` + `scipy.ndimage` (Oracle 2) | Different libraries and different code paths on purpose |
| `pytesseract` + system Tesseract | OCR legibility gate (G05); `eng` required, `hin`,`tam` Tier 2 |
| `imagehash`, `networkx.weisfeiler_lehman_graph_hash` | Near-duplicate detection (G09) |
| JSONL + Parquet + DuckDB | Human-inspectable items; fast analysis without a server |
| SQLite (`sqlite3`) | LLM response cache keyed by hash; zero setup |
| `httpx` async, `tenacity`, `aiolimiter` | Concurrent model calls with retry and rate limiting |
| `scikit-learn` | Learned-shortcut audit (B05–B07) |
| `statsmodels`, `scipy.stats` | Wilson / Clopper–Pearson intervals, McNemar, GLM with clustered SEs |
| FastAPI + uvicorn | Small typed API for the demo |
| React + TypeScript + Vite + Tailwind + Recharts | Fast demo UI; can build to a static bundle for replay |
| Docker (Debian slim base) + GitHub Actions | Native deps (Tesseract, fonts) pinned; clean-room installs |
| `pytest`, `hypothesis`, `ruff`, `mypy` (core), `import-linter`, `gitleaks` | Property-based and metamorphic testing, style, types, independence, secrets |

## 5. The most important flow, start to finish: `build` one question group

1. **Seed:** `scene_seed = int(sha256(f"{base_seed}:{index}").hexdigest()[:8], 16)`; `SeedSequence(scene_seed).spawn(6)` gives streams `layout, doors, hazards, labels, questions, render`.
2. **Scene:** `families/evac/scene.py` samples knobs (or reads a fixed config), builds the footprint, archetype, rooms, doors, exits, stairs/lift, hazards, blocked doors, markers → `SceneSpec`; `G01_schema` runs.
3. **Question:** a skill (say `sk06_persona_route`) checks preconditions, forces the target answer class if needed (`force_answer`), asks **Oracle 1** for gold, checks margin (`G03`), records `evidence` ids and `shortcut` fields.
4. **Twins:** `twins.py` creates `flip`, `dist`, `abl`, `abl_ctrl` scene variants and re-asks Oracle 1 (possible-worlds oracle for `abl`).
5. **Render:** each distinct scene variant → clean presentation PNG + `render_meta` + overlay; degradation (if level ≥1) applied afterwards with a recorded `degradation` block.
6. **Verify:** `verify/oracle2` rasterises the ID-buffer from the spec with its own numpy code, extracts rooms/doors/hazards/blocked/exits from pixels, solves with `scipy` Dijkstra, returns an answer; `G06` compares to Oracle 1. Gates `G04, G05, G07, G09, G11, G12` run on images; `G08, G10` run at build level.
7. **Write:** accepted items → `items.jsonl`; rejects → `rejections.jsonl` with reason code; `MANIFEST.json` gets SHA-256 of every file; yield funnel counters are saved.

## 6. Key trade-offs

| Decision | Alternative | Why this won |
|---|---|---|
| Files + DuckDB | PostgreSQL | No server; judges run offline; data is append-only batch |
| Pillow rendering | Cairo/Skia | One dependency; enough for axis-aligned plans; ID-buffer is separate anyway |
| Separate numpy ID-buffer for Oracle 2 | Reuse renderer output | Independence of geometry code is the point of the second oracle |
| Rooms as convex rectangles | General polygons | Straight-line in-room distance is exact; non-convex is Tier 2 |
| Door-midpoint routing graph | Full visibility graph | Simple, deterministic, explainable; documented as an approximation |
| Abstention as a **variant** (`abl`) | A separate skill | Reuses every skill's question; possible-worlds oracle decides gold |
| Tier-2 knobs unaudited | Audit everything | A human audit is only valid on a frozen commit; fewer audited knobs ⇒ stronger claims |
| Live + static demo | Live only | Venue Wi-Fi risk |

## 7. What would change at production scale

Run generation as sharded jobs (one shard per `base_seed` range) on a queue (e.g. a job runner on Kubernetes) writing Parquet to object storage; store images content-addressed in a blob store; move the response cache to a managed key-value store; add schema registry and dataset versioning (e.g. Delta/Iceberg); run Oracle 2 and OCR as GPU/CPU autoscaled workers; add a review UI for human audits with inter-annotator tracking; add authentication, quotas and audit logging to the API; and add continuous re-calibration of difficulty as models change.

## 8. Security notes (short; this system has no sensitive data)

- Secrets only in environment variables; `.env.example` lists names; `gitleaks` in pre-commit and CI.
- Model output is untrusted: parsed with `json.loads` into pydantic models; never `eval`.
- API validates IDs with `^[a-z0-9_\-]{1,96}$` and serves files only from `EVACFACTORY_DATA_DIR` (no path traversal); CORS limited to the demo origin; `ask` rate-limited.

## 9. Assumptions

- Linux x86-64 Docker is the reference environment.
- Target models are reachable through at least one of the four adapters; if not, `openai_compat` with a local open-weight model is the fallback.
- No mandatory sponsor technology has been announced.
