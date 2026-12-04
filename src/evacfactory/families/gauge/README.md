# Gauge Family (`gauge`)

Second synthetic image family proving `Plugin` reuse across generation, rendering, verification gates, evaluation harness, and Validity Card reporting.

- **Vocabulary (synthetic):** `bar` (`0–10`), `°C` (`0–120`), `rpm` (`0–6000`), `V` (`0–250`).
- **Skills (`gk01`–`gk06`):** `gk01_read_value`, `gk02_closest_to_red`, `gk03_in_red_zone`, `gk04_compare`, `gk05_nonexistent`, `gk06_count_red`.
- **Oracle 2:** Reads the saved RGB panel image. It fits each needle axis from the interior red pixels, finds the red band from the outer arc, and uses caption and scale labels from render metadata. Numeric readings use a tolerance of 2% of the dial's span. Counts and categorical answers must agree exactly. Pixel resolution can make close readings ambiguous, so builds can reject items when the oracles disagree.
- **Scope & Limitations:** Thin 6-skill dial-panel family (no personas; `cad` style only; `flip`/`dist` edits only). Gauge results are reported separately under `second_family` on the Validity Card and never mixed into `evac` headline metrics.

```sh
uv run evacfactory build --family gauge --seed 8 --n 6 --tier 0 --out data/builds/b0008-g0
uv run evacfactory verify --build data/builds/b0008-g0 --strict
```
