# EvacFactory — 3-Minute Pitch & Q&A

## 3-Minute Demo Outline
1. **Hook (0:00–0:30):** Multimodal models often guess "nearest exit" by straight-line Euclidean distance, ignoring blocked doors, fire hazards, or wheelchair accessibility. EvacFactory is a seeded visual task factory that catches and measures those shortcuts.
2. **Dual Oracles & Gates (0:30–1:10):** Every floor plan is generated deterministically from a seed, solved independently by Oracle 1 (graph Dijkstra) and Oracle 2 (pixel/ID-buffer solver with zero shared oracle/render imports), and filtered through 12 automated gates (`G01`–`G12`).
3. **Metamorphic Twins & GVS (1:10–1:50):** Each question ships as a 5-variant group (`orig`, `flip`, `dist`, `abl`, `abl_ctrl`). Grounded Validity Score (`GVS`) requires getting the whole group right, exposing shortcut gaps.
4. **Live/Replay Exam Hall Demo (1:50–2:30):** Show `make demo` at `http://localhost:8000`: ask a model, inspect severity & failure-mode chips, flip a door in real time to watch gold update, toggle `wheelchair` persona, and open the Proof & Variants tabs.
5. **Reuse & Validity Card (2:30–3:00):** Show the second family (`gauge` dial panels) passing the same conformance suite and `VALIDITY_CARD.md` / `validity_card.json` tying every metric to a reproducible CLI command.

## Judge Q&A
1. **How do you prevent data leakage / shortcuts?** Learned baselines (`B05`–`B07`), heuristic baselines (`B01`–`B04`, `B08`), permutation-tested `G10_lexical_leak`, and metamorphic twins (`flip`/`dist`/`abl`).
2. **How do you know Oracle 1 has no bugs?** Independent pixel-derived Oracle 2 (`G06_oracle_agree`, enforced by `import-linter` contract `oracle2-independence`) plus 120-item human audit with Clopper–Pearson upper bound.
3. **Does it run offline without API keys?** Yes: `make verify` and `make demo` (replay mode + `export-replay` static bundle) require zero network or keys.
4. **Can the factory extend to other domains?** Yes: `families/_template/` + `families/gauge/` prove the `Plugin` protocol and shared conformance suite.
5. **How are safety-critical errors weighted?** Blocked-exit / hazard violations are tagged `critical` (weight 1.0) vs minor metric/label errors (`minor`, weight 0.1) in `safety_score`.
6. **How is statistical rigor enforced?** Pre-registered `ANALYSIS_PLAN.md` (commit hash recorded in `README.md`), Wilson CIs, exact McNemar with Holm correction, and scene-clustered Binomial GLMs.
7. **How fast can a judge verify?** `make verify SEED=7 N=50` runs end-to-end in under 2 minutes; `make demo` loads in <3 s.
