# Validation Gates, Baselines, Audit and Validity Card (`verify/`)

Owners: **SQ4** (gates, Oracle 2), **SQ6** (shortcut audit, audit statistics, card), **SQ10** (red team: tries to break everything here). This file replaces a model card: no model is trained, so "model limitations" become **dataset validity evidence**.

## 1. Gate interface

```python
class GateResult(BaseModel):
    gate: str                  # e.g. "G03_margin"
    passed: bool
    value: float | dict | None # measured quantity
    threshold: float | None
    reason_code: str | None    # set when passed=False, e.g. "MARGIN_FAIL"
    detail: dict | None

class Gate(Protocol):
    gate_id: str
    level: Literal["scene", "item", "build"]
    def check(self, ctx: GateContext) -> GateResult: ...
```

`GateContext` carries `scene`, `item`, `render_meta`, paths to the PNGs/ID-buffer, and (for build gates) the whole accepted set. `gates/registry.py` runs gates in fixed order and stops an item at its first failure for item-level gates (all results are still logged for audited items). Every rejection writes one line to `rejections.jsonl`: `{item_id|scene_id, gate, reason_code, value, ts}`.

## 2. Gates (all thresholds from `core/constants.py`)

| Gate | Level | Check | Pass rule | Reason codes |
|---|---|---|---|---|
| `G01_schema` | scene | Pydantic validation + invariants (`generator-spec.md` §2) | all invariants hold | `SCHEMA_FAIL`, `GEN_FAIL` |
| `G02_precondition` | item | Skill preconditions and force-answer targets (`question-oracle-spec.md` §3) | `preconditions()` empty | `PRECOND_FAIL` |
| `G03_margin` | item | Best vs runner-up distance margin (and rank 2–3 for `sk11`; maximiser margin for `sk05`) | ≥ `max(2.0 m, 10%)` | `MARGIN_FAIL` |
| `G04_visibility` | item | For each evidence element, `visible_frac` from ID-buffer minus label/clutter/patch boxes; legend ↔ `legend_items` match; required symbols present | `visible_frac ≥ VIS_MIN (0.9)` for all evidence | `VIS_FAIL`, `LEGEND_MISMATCH` |
| `G05_ocr` | item | Tesseract on every `label_boxes` entry referenced by the question (exit letters, referenced room labels, scale text) on the **final** image | normalised Levenshtein ≤ `OCR_MAX_NLED` (0.10) | `OCR_FAIL` |
| `G06_oracle_agree` | item | Oracle 1 vs Oracle 2 (rules in `question-oracle-spec.md` §6) | agree | `O2_DISAGREE` |
| `G07_min_stroke` | item | At the 1024-px-long-side normalisation: wall stroke, door gap, label height | ≥ 2 px, ≥ 8 px, ≥ 12 px | `STROKE_FAIL` |
| `G08_balance` | build | Per skill: chi-square test of gold-class uniformity (for balanced skills) and of gold-option position uniformity; euclid-decoy and persona-sensitivity quotas | p ≥ `BALANCE_P_MIN` (0.05) and quotas met | `BALANCE_FAIL` (re-sampling instruction) |
| `G09_dedup` | build | WL graph hash (`WL_ITER=3`, node attrs: kind, hazard, exit; edge attrs: blocked) must be unique per (skill, style); pHash Hamming > `PHASH_HAMMING_MAX` (6) between same-style images of different scenes | no duplicates | `DUP_STRUCT`, `DUP_PHASH` |
| `G10_lexical_leak` | build | For each question template, mutual information between template/surface tokens and the gold class (permutation-tested) | not significant at 0.01 after Holm | `LEXICAL_LEAK` |
| `G11_twin_validity` | item | Flip changes gold; dist keeps gold; abl gold per possible worlds; locality ≤ `FLIP_MAX_DIFF_FRAC` | all hold | `TWIN_FAIL` |
| `G12_determinism` | build | Re-render 20 random items and compare SHA-256; re-run Oracle 1 on 200 items | identical | `NONDETERMINISM` |

**Yield funnel (stored in `gates/summary.json`):** counts after each gate for `generated → G01 → G02 → G03 → G04 → G05 → G06 → G07 → twins → G11 → G09 → G08 → final`, plus top reason codes. The funnel and cost per validated item go on the Validity Card.

## 3. Baselines (all reported against chance, per skill and band)

| Baseline | What it tests | Method | Cost |
|---|---|---|---|
| `B01_blind` | Language-only solvability | A cheap model answers the question **without the image** (prompt says no image is available; must still output JSON) on ~300 items | credits |
| `B02_image_swap` | Reliance on the specific image | Same question paired with a **different** scene's image on ~300 items | credits |
| `B03_euclid_nearest` | Straight-line shortcut | Answer = exit with min Euclidean distance (computed from spec) | none |
| `B04_majority_prior` | Answer prior | Always the most common gold class per skill (train seeds), plus "first/last option" | none |
| `B05_learned_text` | Template/wording leak | TF-IDF (word 1–3-grams) + logistic regression on question text → gold; train on a separate **training build** (`--seed 5001 --n 2000`), test on the final build (base seed 7) | none |
| `B06_learned_meta` | Metadata leak | Gradient boosting on `n_rooms, n_exits, loop_density, label lengths, option positions, n_blocked, n_hazards, north_deg…` | none |
| `B07_learned_imagestats` | Global image statistics leak | Logistic regression on 16×16 grayscale thumbnail + colour histogram | none |
| `B08_random` | Chance | Uniform over options (or class prior for number/set) | none |

**Decision rule:** a baseline "leaks" if its accuracy exceeds chance by more than its 95% Wilson half-width **and** by ≥5 points on any skill. A leak triggers: rebalance/resample (G08), fix the template or generator, regenerate, and rerun. Results for **every** baseline (leaking or not) go on the card.

**Seed hygiene for learned baselines:** train on the separate training build (public base seeds in `5000–9999`) and test on the final build (base seed 7); assert zero `scene_id` overlap, so a scene never appears on both sides.

## 4. Build-level checks and metrics

- **Variation metrics:** Shannon entropy (bits) of skill distribution; number of distinct WL-hash classes; knob-grid coverage (share of cells in the binned `n_rooms × loop_density × clutter` grid with ≥3 items); near-duplicate rate (G09).
- **Class balance table:** gold-class counts per skill and per band.
- **Quartet completeness:** share of groups with all supported variants.

## 5. `verify` command semantics

`evacfactory verify --build <dir> [--sample N] [--strict]`:
1. Check `MANIFEST.json` hashes for every file.
2. Re-run G01, G03, G06, G07, G09, G11, G12 (G04/G05 on a sample unless `--strict`).
3. Re-run Oracle 1 and Oracle 2 on all items; compare to stored gold.
4. Recompute baselines B03, B04, B08 and learned B05–B07 (cheap).
5. Exit code 0 only if every check passes; otherwise print the failing gate with item ids. **No network and no API keys are ever required.**

## 6. Human audit protocol (`verify/audit/`)

1. **Freeze:** the generator code is frozen (git tag `audit-freeze`) **before** the audit; any later generator change invalidates it and triggers a re-audit.
2. **Sample:** `audit-sample --n 120 --seed 99` draws a **stratified random** sample over `skill × band` (≥2 per cell where possible) from the final build. Images and questions only (no gold) go into `audit/sheet_<auditor>.csv` with columns `item_id, image_path, question_text, options, answer`.
3. **Auditors:** 3 people, independent, ≤90 s per item, answering from the image alone; one **adjudicator** (not an auditor) resolves disagreements with gold.
4. **Defect definition:** an item is defective if, after adjudication, the gold is wrong **or** the item is ambiguous (two defensible answers) **or** the evidence is not visible/legible.
5. **Statistics (`audit-score`):** per-auditor accuracy vs gold; Fleiss' κ among auditors; defect count `d` out of `n`; **exact (Clopper–Pearson) one-sided 95% upper bound** on the defect rate. With `d=0`: `n=60 → 4.9%`, `n=120 → 2.5%`, `n=200 → 1.5%` (the "rule of three", 3/n).
6. **If defects are found:** fix the generator, re-freeze, regenerate, **re-audit a fresh sample**. **Never edit generated outputs by hand.**
7. **Kill criterion:** ≥2 defects in the first 60 audited items ⇒ stop feature work and fix before continuing.

## 7. Validity Card (the one-page deliverable)

Generated by `evacfactory card` as `VALIDITY_CARD.md` (human) and `validity_card.json` (machine). **Every number must be reproducible by a command listed on the card.**

```jsonc
{
  "build_id":"b0007-t1","commit":"…","generated_at":"…","audited":true,
  "counts":{"n_scenes":400,"n_groups":0,"n_items":0},
  "yield_funnel":{"generated":0,"G01":0,"G02":0,"G03":0,"G04":0,"G05":0,"G06":0,"G07":0,"G11":0,"G09":0,"G08":0,"final":0,
                  "top_rejections":[["MARGIN_FAIL",0]],"items_per_hour":0,"cost_per_validated_item_usd":0},
  "oracle2":{"agreement_rate":0,"n_compared":0,"discarded":0,"status":"implemented"},
  "baselines":{"B01_blind":{"overall":0,"by_skill":{}},"…":{}, "chance":{"by_skill":{}}},
  "human_audit":{"n":120,"accuracy_mean":0,"fleiss_kappa":0,"defects":0,"upper_bound_95":0,"frozen_commit":"…"},
  "variation":{"skill_entropy_bits":0,"wl_classes":0,"knob_grid_coverage":0,"near_dup_rate":0},
  "quartet":{"complete_groups":0,"triples":0},
  "models":[{"id":"…","acc_overall":0,"acc_by_band":{"easy":0,"medium":0,"hard":0},"gvs":0,"safety_score":0,"format_failure_rate":0}],
  "findings":["…","…","…"],
  "second_family":{"family":"gauge","conformance":true,"oracle2_status":"…"},
  "limitations_ref":"LIMITATIONS.md",
  "commands":{"verify":"make verify SEED=7 N=500","report":"make report"}
}
```

Layout of `VALIDITY_CARD.md` (fits one printed page): (1) headline row of 6 numbers; (2) yield funnel; (3) baselines vs chance table; (4) human audit box; (5) variation box; (6) model results by band and skill (compact); (7) three findings; (8) limitations pointer; (9) "reproduce this card" commands.

## 8. Assumptions

- Tesseract accuracy on clean synthetic English labels is high enough that the 0.10 threshold rejects genuine legibility problems without rejecting many good items; tune on Day 4 using 200 items, then **freeze**.
- Cheap blind/swap model calls are affordable (~600 calls); if not, use the open-weight model for B01/B02 and say so on the card.
