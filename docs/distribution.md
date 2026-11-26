# Distribution and Submission (replaces `deployment.md`)

Owner: **SQ8**. This project ships as **a repository, a Docker image and a Hack2skill submission**, not as a hosted cloud service. "Shipping" means a judge can clone it, run two commands with no keys, and inspect evidence.

## 1. What ships

| Artifact | Where | Notes |
|---|---|---|
| Source repo (`evac-factory`) | GitHub (visibility per hackathon rules; private with judge access if public is not required) | Tag `v1.0.0-submission` on the submitted commit |
| Docker image `evac-factory:1.0.0` | Built by CI, saved as `evac-factory-1.0.0.tar` attached to the release; Dockerfile in the repo | Includes Tesseract (`eng`; `hin`,`tam` only if Tier 2 is on), fonts, Python deps from `uv.lock` |
| Sample outputs | `data/samples/` (≈60 items with images, overlays, golds, gates) | Randomly sampled with a recorded seed, not cherry-picked |
| Validation evidence | `VALIDITY_CARD.md`, `reports/` (figures/tables), `ANALYSIS_PLAN.md`, `tests/` | |
| Technical explanation | `docs/` (the 16 spec files) + `README.md` architecture section | |
| Demo | Live app + `make demo` (replay) + recorded video | |
| Full dataset build (optional) | Release asset `b0007-t1.tar.zst` + SHA-256, or regenerate via `make generate SEED=7 N=400` | ≈0.8 GB; regeneration is the supported path |

## 2. Mapping to the Hack2skill submission list

| Requirement (from the FAQ) | Where it is satisfied |
|---|---|
| Runnable source code, clean repo with setup and execution instructions | `README.md` Quickstart; `make setup`; Docker |
| Sample outputs that judges can inspect | `data/samples/`, `reports/figures/` |
| Validation evidence: tests, benchmarks, evaluation metrics | `VALIDITY_CARD.md`, `tests/` (CI badge), `reports/`, `make verify` |
| Technical explanation and demo | `docs/architecture.md`, `docs/ux-flows.md`, video, live demo |

## 3. Judge quickstart (put verbatim at the top of the README)

```bash
git clone <repo> && cd evac-factory
docker build -t evac-factory:1.0.0 .
docker run --rm -p 8000:8000 evac-factory:1.0.0 make demo      # offline replay demo at http://localhost:8000
docker run --rm evac-factory:1.0.0 make verify SEED=7 N=50     # regenerates 50 scenes and runs ALL gates, no API keys
# optional, needs keys:  docker run --rm -e ANTHROPIC_API_KEY=… evac-factory:1.0.0 make eval MODEL=<id>
```

Target: both no-key commands finish in **≤10 minutes** on a laptop from a clean clone. CI runs this exact sequence in a fresh runner (the **clean-room test**).

## 4. Build and release pipeline (GitHub Actions)

| Workflow | Trigger | Stages |
|---|---|---|
| `ci.yml` | every push/PR | `ruff` → `mypy` (core) → `import-linter` → `pytest` (unit, property fast, conformance) → smoke `verify` (`SEED=1 N=5`) → `gitleaks` |
| `nightly.yml` | 02:00 daily | fuzz 10,000 seeds (generation only) → `verify` on 200 random seeds → Oracle 1 vs Oracle 2 agreement stats → Docker build + clean-room run → upload logs |
| `release.yml` | tag `v*` | Docker build → save tarball → attach `VALIDITY_CARD.md`, `reports/`, hashes |

**Environment strategy (hackathon-simple):** `dev` (laptops, `uv`), `ci` (GitHub runner), `demo` (the Docker image). No staging or production cloud.

## 5. Monitoring and "how will I know it's broken during the demo"

- `GET /api/v1/health` shows mode, version, commit; the app footer shows the same.
- Backend logs structured JSON lines to `data/logs/` (request id, route, latency, error code).
- A **pre-demo smoke script** (`scripts/predemo.sh`): health check → generate a scene → render → ask a cached model → score → door flip → proof tab → card. Fails loudly with the broken step.
- During the live demo, a second terminal tails `data/logs/`; any `error` triggers the replay fallback.

## 6. Rollback plan if a last-minute change breaks the demo

1. Every submission candidate is a tag (`v1.0.0-rc1`, `rc2`, …). The **last green** tag is the fallback.
2. `git checkout <last-green-tag> && docker run … make demo` restores the demo in under two minutes.
3. The recorded demo video and the printed Validity Card are the final fallbacks.
4. **Freeze rule:** after Fri 4 Dec 12:00, only fixes that restore the last-green behaviour are allowed.

## 7. Cost estimate

| Item | Estimate |
|---|---|
| Compute for builds | Laptop/CI CPU only: ≈$0 (CI minutes within free tier or a small team plan) |
| Model evaluation | `calls ≈ models × (1500 + 600 + 300 + 300) + 600` (see `evaluation-harness.md` §4); dollar cost = calls × tokens × provider price from `configs/models.yaml` — **fill after the dashboard check**; `--dry-run` prints it before any spend |
| Hosting | $0 (no hosted service); optional static replay on GitHub Pages |
| Storage | ≈1 GB local per full build |

## 8. Security and secrets (short; no sensitive data in this project)

- **Secrets:** only environment variables; `.env.example` lists names with empty values; `.env` is git-ignored; `gitleaks` pre-commit and CI; before submission run `gitleaks detect --log-opts="--all"` on full history. If a key ever leaks, **revoke it first**, then clean history.
- **Untrusted input:** model output is parsed with `json.loads` + pydantic; never executed. API IDs validated by regex; files served only from `EVACFACTORY_DATA_DIR`.
- **Licences:** repo under MIT; fonts Noto (SIL OFL) with licence files in `assets/fonts/`; third-party libs recorded in `THIRD_PARTY.md`.
- **Content:** images are synthetic buildings; no personal data; `LIMITATIONS.md` states the work is a reasoning test, not fire-code compliance or safety advice.

## 9. After the hackathon (versioning)

Semantic versioning for the code (`1.x`), `schema_version` for data (`data-model.md` §8), `render_version` for pixel output. Any change that alters a dataset hash bumps `render_version` or `generator_version` and regenerates `MANIFEST.json`. Planned: publish the generator as a PyPI package and the dataset on a public hub with a datasheet.

## 10. Assumptions

- The hackathon accepts a repo link plus attachments (video, PDF of the card). If it requires uploads only, attach a zip of the repo without `data/builds/` and a link to the release tarball.
- Rules on keys (assumed: no keys in code), manual fixes (assumed: not allowed) and judge-run code (assumed: possible) are confirmed on the dashboard on Day 1.
