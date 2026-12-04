# Limitations

1. **Synthetic-to-real gap:** Floor plans are generated on a synthetic orthogonal grid with canonical CAD/blueprint/sketch symbols rather than scanned architectural PDFs.
2. **Human audit bound:** The Clopper–Pearson 95% one-sided upper bound on the defect rate depends on the exact audited sample size `n` (e.g., `d = 0` in `n = 120` gives an upper bound of `0.0247`, i.e., ≤2.47% defect rate).
3. **Severity weights:** Safety score weights (`critical = 1.0`, `major = 0.5`, `minor = 0.1`) reflect domain judgement for blocked-exit/hazard errors vs minor label/metric errors.
4. **Exclusions & Tier-2:** Tier-2 items and `audited=false` items are excluded from inferential statistics per `ANALYSIS_PLAN.md` §5.
5. **Unresolved shortcuts:** Any baseline (`B01`–`B08`) exceeding chance beyond its Wilson CI half-width is documented on the Validity Card and in `reports/shortcut_audit.md`.
