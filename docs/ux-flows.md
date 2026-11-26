# UX Flows (demo app, `web/`)

Owner: **SQ7**. The app exists to make **trust and failure visible in four minutes**. It shows only what the pipeline already proves; it never invents results. Stack: React + TypeScript + Vite + Tailwind + Recharts. Two build modes: `VITE_MODE=live` (talks to `/api/v1`) and `VITE_MODE=static` (reads the bundle from `export-replay`, no backend, no network).

## 1. Screens

| Route | Screen | Purpose |
|---|---|---|
| `/` | **Exam Hall** (main demo) | Generate, ask, score, flip a door, switch persona, open the proof |
| `/results` | **Results** | Skill × band heatmap per model, quartet/GVS, persona gap, abstention, failure modes |
| `/card` | **Validity Card** | The one-page card rendered from `validity_card.json` |
| `/about` | **How it works** | The pipeline diagram and limitations, for judges who want depth |

## 2. Exam Hall layout

- **Left column (controls):** Seed (number, default random public seed), Skill (dropdown of `sk01…sk12`, Tier-0 first), Persona (toggle `default | wheelchair`, auto-set by skill), Difficulty band (segmented `easy | medium | hard`), Style (`cad` default), **Generate** button.
- **Centre (plan):** the image with an overlay layer: toggle **Show true route / evidence** (from `/items/{id}/overlay`), hover over doors to highlight (hit-boxes from `render_meta.elements`), **click a door to flip it** (calls `POST /edits`).
- **Right column (question and result):** question text, options (read-only list), model selector (from `/models`), **Ask model** button, a result card (see §4), and tabs: **Proof**, **Variants**.
- **Footer strip:** mode badge (`LIVE` or `REPLAY`), commit hash, link to the Validity Card.

## 3. Core flows

**F1 Generate and ask (the happy path)**
1. User presses **Generate** (or the app auto-generates on load from `data/samples/` in replay mode).
2. Image appears in ≤3 s (live) or instantly (replay); question and options appear.
3. User selects a model and presses **Ask model**; spinner with elapsed time; result card appears.
4. Result card: big **✓ Correct** (green, check icon) or **✗ Wrong** (red, cross icon); the model's answer; the gold answer; severity chip (Critical / Major / Minor); failure-mode chips (e.g. "ignored the blocked door", "used straight-line distance"); latency; source badge (`live` | `replay`).
5. Toggling **Show true route** overlays the gold route in green and, if the answer was a route or an exit, the model's chosen exit in red.

**F2 Door flip (the memorable moment)**
1. User clicks a door on the plan (cursor changes; tooltip "Click to block/unblock").
2. A confirmation toast: "Door D12 blocked. Recomputing…"; the plan re-renders with the red ✕; question stays; gold updates; a banner says **"Correct answer changed: Exit B → Exit A"** (or "unchanged" if not).
3. User presses **Ask model** again. The result card shows whether the model **changed its answer with the picture**. A small badge shows "Both oracles agree ✓".

**F3 Persona switch**
1. User toggles **Persona: wheelchair**; the skill switches to `sk06` on the same scene and start.
2. Banner shows the persona rules ("cannot use stairs or exits marked Steps").
3. The gold exit updates; model is asked again; user sees the persona gap live.

**F4 Proof panel (trust in 20 seconds)**
- Tab **Proof** shows: gate badges `G01…G12` (✓/✗ with values), "Oracle 1 = Oracle 2 ✓", evidence visibility, shortcut baselines for this skill vs chance (mini bar), human audit status ("in audit sample: yes/no"), and a link to "Reproduce: `make verify SEED=<seed> N=1`".
- Tab **Variants** shows the twin images side by side (`orig / flip / dist / abl / abl_ctrl`) with their golds, and the model's result on each (if run). A **GVS** chip says "Genuine-vision: 4/4" or "2/4".

**F5 Results**
- Select run and model(s); heatmap (skill × band) with accuracy and 95% CI on hover; panels for quartet/GVS, persona pairs, abstention matrix, failure-mode bars, safety score. Every panel has a one-line caption and a "table/figure ID" label (e.g. `F3`).

**F6 Offline replay**
- `make demo` serves the replay build. The `REPLAY` badge is always visible; live-only controls (seed generation, door flip) are replaced by **pre-computed twins** with a "Flip door (precomputed)" button so the story still works offline.

## 4. States and what changes

| State | Display |
|---|---|
| Loading generate | Skeleton plan + "Generating…" with elapsed seconds; timeout at 10 s ⇒ load a sample group and show "Using a pre-built example" |
| Ask in progress | Disabled controls, spinner, elapsed timer; cancel button |
| Model unavailable | Switch to replay response automatically with a visible "Replayed" badge |
| Parse failure | Shows "Format failure" (grey), raw text in an expandable box; counted separately in results |
| Error | Toast with `error.code` and message; the plan stays visible |
| Empty results | "Run `make report` to produce results" message |

## 5. Accessibility

- Colour is never the only signal: ✓/✗ icons and words accompany green/red; symbols in plans follow `generator-spec.md` §5.
- Keyboard: Tab order controls → plan (doors are focusable with Enter to flip) → question → result; visible focus ring.
- Images have `alt` text from the question and a hidden description ("Evacuation plan with 14 rooms, 3 exits…").
- Contrast ≥ WCAG AA; font ≥14 px; the results panels support text-only table view.
- No auto-playing animation; reduced-motion respected.

## 6. What makes the 3–4 minute demo feel polished

- **Instant first paint:** the app opens on a pre-generated sample; "Generate" is optional.
- **Latency hiding:** replay answers appear in <300 ms; live asks show progress.
- **One narrative thread:** wheelchair persona, a decoy exit, a door flip. The rest hides behind tabs.
- **Always-visible trust:** the proof tab is one click away; the Validity Card link is in the footer.
- **No dead ends:** every error has a fallback to replay.

## 7. Pitch (3 minutes) and Q&A prep

| Time | Content |
|---|---|
| 0:00–0:30 | The hook and problem: "Would you trust an AI to pick your parent's exit?" |
| 0:30–1:30 | The factory and why its items are trustworthy (the pipeline diagram; Oracle 1 vs Oracle 2; human audit bound) |
| 1:30–2:30 | Live demo: generate, ask, door flip, persona switch, proof panel |
| 2:30–3:00 | Findings, limitations, reuse (second family), close |

| Likely question | Short answer (source) |
|---|---|
| How do you know the answers are right? | Two independently written oracles; audit on the frozen commit with a stated defect bound (`validation-gates.md` §6) |
| Isn't it just a maze? | Heuristic and learned baselines fail; persona, scale, legend, orientation and abstention; perception vs reasoning probe |
| Won't models saturate? | Difficulty knobs, reusable engine, diagnostic value at any score |
| Is synthetic realistic enough? | Stated limitation; degradation levels 1–2 audited; this tests reasoning, not compliance |
| Cost of 10,000 items? | Generation uses no model calls; cost per validated item is on the card |
| Could labs train on it? | Generator + public seeds + private seed range |
| What did models get wrong, and why does it matter? | Failure-mode attribution and consequence-weighted score |

## 8. Assumptions

- The demo runs on a laptop at 1080p; mobile layout is out of scope.
- Door hit-testing relies on `render_meta.elements[].bbox_px` for the **clean** (non-degraded) render; demo scenes use `degradation=0`.
