# Phase 11: Hardening, Documentation & Submission

## Header

- **Goal (done means):** From a clean clone on a fresh machine, a judge can run `make demo` and `make verify SEED=7 N=50` (no keys) successfully; the repo has no secrets; docs match the code; the Validity Card, findings and limitations are final; a backup video exists; the submission is **entered on Hack2skill by Fri 4 Dec 18:00** with a confirmation saved.
- **Squads:** **SQ8** (lead), with **all squads** for fixes, **SQ7** (demo/video), **SQ6** (card/README numbers), **SQ10** (final QA).
- **Window:** Thu 3 Dec (hardening, docs, clean-room) – Fri 4 Dec (freeze at 12:00, submit by 18:00); Sat 5 Dec buffer (fixes only). **Share:** 7%.
- **Preconditions:** Phases 6–9 done (`tier0-freeze`, `audit-freeze`, `phase-9-done`, `phase-8-done`, final `validity_card.json`); Phase 10 done or cut; `docs/rules.md` current; no open `freeze-exception` issues.
- **Specs implemented:** `distribution.md` (all sections), `testing.md` §6 (manual QA), §2 T-PLT-01…03, `readme.md` (final), `prd.md` §8 (success metrics checked), `ux-flows.md` §7 (pitch), `edge-cases.md` EC-15, EC-17, EC-47, EC-48, `roadmap.md` §3 D8–D10.

## Task breakdown

### A. Documentation sync and honesty (Thu 3 Dec morning)
1. **`scripts/check_docs_sync.py`** (SQ8): verifies (a) every constant in `docs/project-structure.md` §3.4 equals `core/constants.py`; (b) every enum value in §3.1 exists in `core/schemas.py`; (c) every skill/gate/baseline id in the registry appears in code; (d) every CLI command in `docs/api-spec.md` §3 exists in `cli.py`; (e) every endpoint in §2 exists in the OpenAPI document; (f) no `TODO` or `TBD` strings in `docs/`, `README.md`, `LIMITATIONS.md`. Fix mismatches **in docs unless the code is wrong**; wire into CI (`ci.yml` job `docs-sync`).
2. **`README.md` final** (SQ8 with SQ6): one-line pitch; **judge quickstart** at top (`distribution.md` §3 commands, verbatim); key features; stack; links to each `docs/` file; Validity Card headline numbers pasted **from `validity_card.json` by script** (`scripts/render_readme_numbers.py` replaces marked blocks); pre-registration hash; team and squads; limitations pointer; second-family section (or "template only" if Phase 10 was cut).
3. **`LIMITATIONS.md` final** (from Phase 9 + `roadmap.md`/`readme.md` bullets); **`THIRD_PARTY.md`** (every dependency's licence from `uv.lock` via `scripts/gen_third_party.py`, fonts OFL, Tesseract Apache-2.0); `LICENSE` (MIT).
4. **`docs/known-issues.md`**: every unresolved defect or deviation from spec (honest list), each with impact and workaround.

### B. Hardening (Thu 3 Dec)
5. **Security and secrets:** run `gitleaks detect --log-opts="--all"` on full history; run `git grep -nE "(sk-|AKIA|AIza|api[_-]?key\s*=)" -- ':!docs'`; confirm `.env` is absent and ignored; confirm `configs/models.yaml` contains no keys; if anything leaks: **revoke the key first**, then rewrite history only if needed.
6. **Error-path review (SQ10):** run `tests/fuzz/run_fuzz.py --stage full --seeds 20000:21000` (seeds ≥ 10000, i.e. **private range**, to emulate judge-run seeds) and record yield and agreement in `reports/redteam_log.md`; fix crashes only (not yield).
7. **Dependency pinning:** `uv lock --check`; Docker base image digest pinned in `Dockerfile` (`FROM python:3.11-slim@sha256:…` taken from the image used in CI); `npm ci` with `package-lock.json`; record Tesseract version in `gates/summary.json`.
8. **Performance check:** `time make verify SEED=7 N=50` ≤10 minutes on a typical laptop; `make demo` first paint <3 s; if slower, reduce default `N` in docs (not the gates).
9. **Logging and observability:** `data/logs/` rotating; `GET /api/v1/health` shows commit; `scripts/predemo.sh` passes.

### C. Clean-room test (Thu 3 Dec, 15:00 and again Fri 4 Dec, 10:00) — T-PLT-01
10. **Procedure (a person who did not write the Dockerfile):** fresh VM or laptop with only Docker; `git clone <repo>`; run exactly the README quickstart: `docker build -t evac-factory:1.0.0 .`, `docker run --rm -p 8000:8000 evac-factory:1.0.0 make demo` (open the page, run QA items below), `docker run --rm evac-factory:1.0.0 make verify SEED=7 N=50` (exit 0). Record the time of each step and screenshots in `reports/cleanroom_<date>.md`. Any failure → fix and **repeat the full procedure**.
11. **Manual QA checklist (`testing.md` §6)** executed twice by two different people (once Thu, once Fri): all boxes checked or issues filed; results appended to `reports/qa_<date>.md`.
12. **CI mirror:** `nightly.yml` job `docker-cleanroom` runs steps in 10 on a fresh runner; ensure it is green on `main` and on the release candidate tag.

### D. Demo assets (Thu 3 – Fri 4 Dec) — SQ7
13. **Replay bundle final:** `evacfactory export-replay --build data/builds/b0007-t1 --runs data/runs/r001 --out demo/replay/` with real responses; `npm run build:static`; test offline.
14. **Backup video (≈4 min):** follow the demo script (`roadmap.md` §6 / `ux-flows.md` §7): hook → generate → ask → door flip → persona → proof → findings → close; record at 1080p with captions; export `demo/evac-factory-demo.mp4`; **second take** with replay mode only (no network) as the final fallback.
15. **Printed one-page Validity Card:** `VALIDITY_CARD.md` → PDF (`pandoc` or browser print) → `reports/VALIDITY_CARD.pdf`; print 3 copies.
16. **Pitch notes and Q&A:** `docs/pitch.md` containing the 3-minute outline and the seven Q&A answers from `ux-flows.md` §7 with exact numbers pulled from the card.

### E. Submission package and freeze (Fri 4 Dec)
17. **Freeze rule:** after **12:00** only fixes that restore the last-green behaviour are allowed; every candidate is a tag `v1.0.0-rc1`, `rc2`…; the last green RC becomes `v1.0.0-submission`.
18. **Release assets (`release.yml`):** Docker image tar (`evac-factory-1.0.0.tar` via `docker save`), `VALIDITY_CARD.pdf`, `reports/`, `MANIFEST.json` for the final build, `SHA256SUMS`, the demo video; optional full build tarball `b0007-t1.tar.zst` (≈0.8 GB) only if upload limits allow, else rely on regeneration.
19. **Hack2skill submission form:** map items using `distribution.md` §2 (source code link, sample outputs, validation evidence, technical explanation and demo link/video). Use `docs/rules.md` for field requirements and size limits; if a zip is required, produce `evac-factory-submission.zip` (repo without `data/builds/`, `web/node_modules/`, `.git` history optional) and verify it unzips and runs `make verify SEED=7 N=10`.
20. **Submit by Fri 4 Dec 18:00**; save the confirmation (screenshot + email) in `reports/submission_confirmation/`; announce in the channel; tag `v1.0.0-submission`; **no further pushes** to `main` except via the freeze rule.
21. **Saturday buffer (Sat 5 Dec):** only if the clean-room or confirmation failed; otherwise stand down. Sunday 6 Dec is the platform deadline; do not rely on it.

### F. Tests/validation for this phase (named)
- `tests/e2e/test_cleanroom_local.py::test_make_verify_in_container` (marked `slow`; runs in nightly).
- `tests/unit/test_docs_sync.py::test_constants_in_docs_match_code`, `::test_cli_commands_documented`, `::test_openapi_covers_api_spec`, `::test_no_todo_in_docs`.
- `tests/unit/test_readme_numbers.py::test_readme_numbers_match_card_json`.
- `tests/unit/test_secrets.py::test_no_env_file_and_no_key_patterns` (greps tracked files).
- Manual: `reports/cleanroom_*.md` and `reports/qa_*.md` complete (T-PLT-01, T-PLT-02, T-PLT-03).

## Real-world engineering concerns

- **Last-minute change risk:** the freeze rule and RC tags prevent "just one more fix" from breaking a working submission; the rollback is `git checkout <last-green-tag>`.
- **Reproducibility for judges:** README commands are copy-pasteable; no step requires keys; if a step needs >10 minutes, say so.
- **Secrets and licences:** history scan, licence file, font licences, third-party list.
- **Failure of the submission platform:** upload early (Thu night draft if the form allows); keep the confirmation; email `support+innodata@hack2skill.com` with the submission link as a secondary record.
- **Honesty:** `LIMITATIONS.md` and `known-issues.md` are part of the deliverable; do not hide deviations.

## Definition of done

- [ ] Clean-room test passes **twice** (Thu and Fri) on a machine that never had the project, with times recorded; `make verify SEED=7 N=50` exits 0 in the container.
- [ ] `scripts/check_docs_sync.py` exits 0 in CI; no `TODO`/`TBD` in `docs/`; README numbers equal `validity_card.json` (test passes).
- [ ] `gitleaks detect --log-opts="--all"` reports zero findings; no `.env` in the repo; tag `v1.0.0-submission` points to the submitted commit.
- [ ] Manual QA checklist (`testing.md` §6) complete in two independent runs, all items checked.
- [ ] Backup video (`demo/evac-factory-demo.mp4`) plays on a second machine; replay bundle works offline; printed card ready.
- [ ] Submission confirmation (screenshot + email) saved before **Fri 4 Dec 18:00**.
- [ ] Release assets attached: Docker tar, card PDF, reports, manifest, checksums, video.

## Risks and blockers

| Risk | Mitigation |
|---|---|
| Clean-room reveals missing files/commands | Do it Thu 15:00, not Fri; fix and repeat the **full** procedure |
| Submission form rejects large files | Link to the repo/release and attach only the card + video; regeneration instructions in README |
| Docker build slow/fragile on judge machine | Document expected times; provide `docker save` tar; pin digests |
| Last-minute bug found after freeze | Fix only if it blocks the quickstart or invalidates a claim; otherwise add to `known-issues.md` |
| Team fatigue | Rotate QA owners; two-person rule for the freeze tag |

## Time budget

7% of build effort (Thu–Fri). **Cut first:** `docs/pitch.md` extras, printed card copies (keep one), `THIRD_PARTY.md` polish, second video take. **Cut next:** macOS check, optional full-build tarball. **Never cut:** clean-room test, secrets scan, submission confirmation, `make verify`/`make demo` passing.

## Handoff

The project is submitted and frozen. Phase 12 can assume: tag `v1.0.0-submission`, release assets, backup video, replay bundle, printed card, `docs/pitch.md`, and a clean environment to rebuild the demo on finalist laptops. **Tag:** `v1.0.0-submission` (Fri 4 Dec) and `phase-11-done`.

## Assumptions

- The Hack2skill form accepts links plus file attachments; exact limits are in `docs/rules.md` and override this plan.
- The repository may be private with judge access or public, as the rules require; `LICENSE` is MIT either way.
- `pandoc` or a browser print-to-PDF is available for the card PDF.
