# EvacFactory Validity Card

- **Build:** `data\samples` (24 items; 0 quartets, 0 triples)
- **Oracle 2 agreement:** 100.0% (24/24)
- **Human audit:** n=0, defects=0, 95% upper bound=1.0000, Fleiss κ=0.000

## Model Performance

| Model | n | Acc | GVS | Critical Error Rate |
|---|---:|---:|---:|---:|

## Reproducibility Commands

- `build`: `uv run evacfactory build --seed 7 --n 400 --tier 1 --out data\samples`
- `verify`: `uv run evacfactory verify --build data\samples --strict`
- `analyze`: `uv run evacfactory analyze --runs none --plan ANALYSIS_PLAN.md --out reports`
- `card`: `uv run evacfactory card --build data\samples --runs none --out VALIDITY_CARD.md`
