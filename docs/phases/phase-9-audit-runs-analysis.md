# Phase 9: Audit, Final Runs & Analysis

## Header

- **Goal (done means):** The pre-registered `ANALYSIS_PLAN.md` is committed **before** the final model run; a 120-item human audit is completed on the **frozen** build with an exact defect-rate bound; final model runs (main, prompt variants, noise, probe, B01/B02) are complete; `evacfactory analyze` and `evacfactory card` produce all tables/figures and the Validity Card; three findings are written under the findings template.
- **Squads:** **SQ6** (lead), **SQ4** (audit tooling), **SQ5** (runs), **SQ10** (auditor coordination and review), **all squads** (auditor pool: ≥3 auditors + 1 adjudicator who are **not** SQ3/SQ4 authors of the code under audit).
- **Window:** Tue 1 Dec (plan commit; analysis code on mock runs earlier from Mon 30 Nov) → Wed 2 Dec (audit + final runs) → Thu 3 Dec (analysis, card). **Share:** 9%.
- **Preconditions:** Phase 7 done: tag `audit-freeze`, final build `data/builds/b0007-t1` verified, training build `b5001-t1` exists, learned baselines computed. Phase 5 done (runner, probes, scoring). Model access/credits known (`docs/rules.md`), `configs/models.yaml` filled, a `--dry-run` cost estimate approved by the team.
- **Specs implemented:** `analysis-plan.md` (all sections), `validation-gates.md` §3, §4, §6 (audit), §7 (Validity Card); `evaluation-harness.md` §4–§7 (run plan, attribution, probe); `data-model.md` §5 (DuckDB); `api-spec.md` §3 (`audit-sample`, `audit-score`, `analyze`, `card`); `testing.md` §2 T-ANA-01…03; `edge-cases.md` EC-39…EC-43.

## Task breakdown

### A. Analysis plan (Tue 1 Dec, before any final run) — SQ6
1. Copy `docs/analysis-plan.md` to `ANALYSIS_PLAN.md`, replace the draft banner with the final text (hypotheses H1–H6, exclusions, tables T1–T6 and figures F1–F10), fill concrete values: `N_eval`, model list, `run_id`s, bootstrap seed `20261202`, difficulty band thresholds. Review by SQ4 and SQ10.
2. **Commit `ANALYSIS_PLAN.md` (Tue 1 Dec, by 20:00)** with message `docs: pre-register analysis plan` and run `python scripts/record_plan_hash.py` which writes the commit hash into `README.md` under "Pre-registration". Amendments after this point are appended under "Amendments" with date and reason; the original text is never edited.

### B. Analysis code (Mon 30 Nov – Tue 1 Dec on mock runs; SQ6) — `src/evacfactory/analysis/`
3. **`stats.py`** (extends Phase 4): `wilson_ci(k,n,alpha=0.05)`, `clopper_pearson_upper(d,n,alpha=0.05)` (one-sided), `mcnemar_exact(b,c)`, `holm(pvals) -> list[float]`, `bootstrap_ci(values, stat, n=2000, seed=20261202)`, `fleiss_kappa(ratings)`, `chisquare_uniform(counts)`.
4. **`duck.py`**: `build_duckdb(build_dir, run_dirs, out="reports/analysis.duckdb")` creating tables `items, scores, responses, probe, rejections, gates` (columns per `data-model.md` §5) and views `v_group_variants`, `v_quartet`, `v_persona_pairs`, `v_funnel`; flattens `difficulty.knobs` into columns.
5. **`regression.py`**: `fit_difficulty_glm(df) -> GLMResult` (H1; `statsmodels` Binomial GLM, cluster-robust SE by `scene_id`), `fit_knob_glm(df)` (H6), `odds_ratios(result)`.
6. **`attribution.py`**: `failure_mode_shares(df) -> DataFrame` (from `scores.failure_modes`), `perception_vs_reasoning(scores, probe) -> DataFrame` (2×2 per model per `data-model`/`evaluation-harness.md` §7 table), `persona_pairs_test(df)` (H2 McNemar on `v_persona_pairs`), `abstention_test(df)` (H3), `gvs_and_shortcut_gap(df)` (H4 with bootstrap).
7. **`figures.py`**: one function per figure `fig_f1_heatmap … fig_f10_audit(...)` (matplotlib; colour-blind-safe palette; direct labels; caption string stored next to each PNG as `<name>.caption.txt`), outputs to `reports/figures/`; **`tables.py`**: `table_t1 … table_t6` → CSV + Markdown in `reports/tables/`.
8. **`card.py`**: `build_card(build_dir, run_dirs, audit_dir, out_md="VALIDITY_CARD.md", out_json="validity_card.json")` assembling the exact JSON shape in `validation-gates.md` §7 (yield funnel from `gates/summary.json`, `oracle2` agreement from `items.jsonl`, baselines from `baselines/*.json`, `human_audit` from `audit/summary.json`, variation metrics, quartet counts, model rows, findings, commands) and rendering the one-page Markdown layout; also writes `reports/summary_<run_id>.json` for the API (`ResultsSummary`).
9. **CLI wiring:** `analyze` → `analysis.run_all(runs, plan, out)`; `card` → `analysis.card.build_card`; `make report` runs both then prints the card path.
10. **Tests (named):** `tests/unit/test_stats.py::test_wilson_known_values`, `::test_clopper_pearson_zero_of_120_is_0_0247` (T-ANA-01), `::test_holm_monotone`, `::test_mcnemar_exact_known`; `tests/unit/test_quartet.py::test_gvs_counts_only_complete_groups`, `::test_triples_reported_separately` (T-ANA-02); `tests/e2e/test_analysis_mock.py::test_mock_models_reproduce_expected_metrics` (T-ANA-03: mock `perfect`, `euclid`, `random` produce known `acc`/`GVS` within sampling error); `tests/unit/test_card.py::test_card_json_has_all_keys`, `::test_every_card_number_has_command`.

### C. Audit (Wed 2 Dec, 08:30–12:00) — SQ4 tooling, SQ10 coordination
11. **`verify/audit/sample.py::draw_sample(build_dir, n=AUDIT_N, seed=99) -> AuditSample`**: stratified random over `skill × band` (≥2 per cell where possible; proportional remainder), only `audited=true` items on the **frozen** build; writes `audit/sheet_<auditor>.csv` with columns `item_id, image_path, question_text, options, answer` (answer blank) and `audit/gold.csv` (kept by the adjudicator only); prints the build `MANIFEST.json` hash and the `audit-freeze` commit to confirm the audit target.
12. **Run the audit:** 3 auditors work **independently**, ≤90 s per item, images and questions only; one adjudicator (not an auditor) resolves each disagreement with gold: after reading the item they mark `gold_wrong`, `ambiguous`, `evidence_not_visible` or `ok`; files `audit/responses_<auditor>.csv`, `audit/adjudication.csv`.
13. **`verify/audit/score.py::score_audit(audit_dir, build_dir) -> AuditSummary`**: per-auditor accuracy vs gold, Fleiss' κ, defects `d`, `n`, `upper_bound_95 = clopper_pearson_upper(d, n)`; writes `audit/summary.json` including `frozen_commit`; CLI `audit-sample`/`audit-score` wired.
14. **Decision rule:** `d = 0` → proceed. `d ≥ 1` → SQ3/SQ4 triage **immediately**: if a systematic generator/oracle defect is found, fix it (freeze-exception), regenerate the build (`make generate SEED=7 N=400`), **re-run `verify`, tag `audit-freeze-2`, redraw a fresh sample (new seed) and re-audit** (consumes ≈½ day; final runs shift to Wed night/Thu morning). If `d ≥ 2` in the first 60 audited items: stop feature work (kill criterion). Never hand-edit outputs.

### D. Final model runs (Wed 2 Dec, after the audit passes; SQ5)
15. **Dry run and approval:** `uv run evacfactory eval --build data/builds/b0007-t1 --models <ids> --sample 1500 --prompt p1 --run-id r001 --max-usd <cap> --dry-run`; the team lead signs off in the channel.
16. **Runs** (each with `--max-usd` and `--resume`; run overnight if needed):
    - `r001`: main, `p1`, 1,500 stratified items per model.
    - `r002`/`r003`: `p2`, `p3` on a 300-item subset (`--sample 300`, `--seed 2`).
    - `r004`: noise run (`p1`, 150 items, repeated twice: `--repeat 2`; if the runner lacks `--repeat`, run `r004a`, `r004b` with the same seed and **different cache namespace** `--cache-ns r004b`).
    - `r001p`: `probe` on 300 `orig` items.
    - `B01`/`B02`: `evacfactory eval --baseline blind|swap --sample 300 --models <cheapest> --run-id r005b/r005s`.
    - Learned baselines: `uv run python -m evacfactory.analysis.shortcut_audit --train data/builds/b5001-t1 --test data/builds/b0007-t1`.
17. **Quality checks per run:** format-failure rate; error count; share of items scored; if any model has <90% scored, rerun the failures with `--resume` before analysis; exclusions follow `ANALYSIS_PLAN.md` §5.

### E. Analysis and card (Thu 3 Dec) — SQ6
18. `make report` → `reports/analysis.duckdb`, `reports/tables/T1–T6`, `reports/figures/F1–F10`, `VALIDITY_CARD.md`, `validity_card.json`, `reports/summary_r001.json`.
19. **Write findings** in `reports/findings.md` (three headline findings, each citing table/figure ids, stating whether the hypothesis was pre-registered, with CIs and Holm-adjusted p-values). Allowed phrasing follows `analysis-plan.md` §7; no number appears in prose that is not in a table/figure.
20. **`LIMITATIONS.md` final:** audit result, any unresolved leaks, any excluded items, Tier-2 caveats, synthetic-to-real gap, severity weights judgement, rule-of-three/Clopper–Pearson statement with exact `n`.
21. **Hand off numbers:** run `python scripts/check_card_commands.py` which executes every command listed on the card in dry-run mode (or verifies the artefact exists) to satisfy "every number reproducible by a command".

## Real-world engineering concerns

- **Selection bias and p-hacking:** plan committed first; bands from knobs only; any model-filtered subset is labelled "post-hoc" and excluded from inference (EC-42).
- **Cost control:** dry-run, caps, caching; a failed run resumes rather than restarts.
- **Reproducibility:** fixed bootstrap seed; all analysis from files in `data/runs/*` and the build; `make report` is idempotent.
- **Data integrity:** card numbers pulled programmatically from artefacts, never typed by hand.
- **Audit validity:** audit only on the frozen commit; the audit sheet never contains gold; auditors cannot see model outputs.
- **Observability:** each run writes `summary.json` (calls, cache hits, errors, tokens, cost); the card includes total cost and cost per validated item.

## Definition of done

- [ ] `ANALYSIS_PLAN.md` committed on **Tue 1 Dec** before any final-run command; its commit hash is in `README.md`; `git log` shows the plan commit earlier than every `data/runs/r00*/run_config.json` timestamp.
- [ ] `audit/summary.json` exists with `n=120` (≥3 auditors, adjudicator), `frozen_commit` equal to the tag used for the final build, and `upper_bound_95` computed (for `d=0` it equals ≈0.0247).
- [ ] Runs `r001–r004`, `r001p`, `B01`, `B02` complete for every model; ≥90% of planned items scored per model; format-failure rates reported.
- [ ] `make report` completes from a clean checkout of artefacts and regenerates T1–T6, F1–F10 and the card; every number on the card has a command.
- [ ] `reports/findings.md` has exactly three headline findings, each with a figure/table id and interval; hypotheses H1–H4 reported (supported/not supported/inconclusive) with Holm-adjusted p-values.
- [ ] Learned baselines `B05–B07` and heuristic `B03` are on the card against chance; any leak above the rule threshold is fixed or documented.
- [ ] Tests T-ANA-01…03 pass; CI green; tag `phase-9-done` (Thu 3 Dec).

## Risks and blockers

| Risk | Mitigation |
|---|---|
| Audit finds defects | Fix → regenerate → fresh sample → re-audit; the schedule has half a day of slack on Wed night/Thu morning; otherwise report honestly with the observed `d` and bound |
| Credits run out mid-run | Caps, caching, resume; reduce `N_eval` to 1,000 and drop `p2/p3` to 150 **by amending `ANALYSIS_PLAN.md` before running** |
| A model's API is down | Retry later; if unavailable, report it as not evaluated; never substitute silently |
| Analysis code not ready Thursday | It was built on mock runs from Mon; Thursday is execution only; figure polish is the first thing cut |
| Findings are "boring" (e.g. saturation) | Report as is: saturation on clean items plus failures under specific knobs/variants is a valid finding; consequence-weighted and attribution analyses still add value |

## Time budget

9% of build effort: Tue (plan, analysis dev), Wed (audit ≈3.5 h, runs), Thu (analysis ≈ one day). **Cut first:** noise run, `p2/p3` subsets, `B01/B02` reduced to 150 items, figures F6–F8 polish. **Cut next:** probe to 150 items. **Never cut:** committed plan, audit, main run `r001`, card.

## Handoff

Phase 8 can read `reports/summary_r001.json` and `validity_card.json`; Phase 10 reports its card section; Phase 11 packages `VALIDITY_CARD.md`, `reports/`, `ANALYSIS_PLAN.md`, `LIMITATIONS.md` and the audit folder. **Tag:** `phase-9-done` (Thu 3 Dec), plus `results-final` on the commit that produced the final card.

## Assumptions

- At least three auditors and one adjudicator can give ≈3.5 hours on Wed 2 Dec; if fewer people are available, `n=60` is the fallback and the card states `n` and the 4.9% bound.
- The runner supports `--baseline blind|swap`, `--cache-ns` and `--repeat` (small additions to Phase 5's `run_eval`, covered by `tests/unit/test_runner_flags.py`); if not yet implemented, SQ5 adds them Mon 30 Nov.
- Model prices may be unknown; costs are then reported in tokens, and the card says so.
