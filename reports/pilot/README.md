# Tier 1 benchmark pilot

Seed 7 generated eight original evacuation scenes and 65 accepted items across seven skills. The build includes four complete three-variant groups and zero complete five-variant groups. All stored answers agreed with the evacuation pixel solver on this build. Strict verification passed locally with OCR skipped because Tesseract was unavailable. See [build provenance, gate results, and local baseline breakdowns](evidence.json).

| Local baseline | Accuracy over 65 items |
| --- | ---: |
| Straight-line nearest exit | 12.3% |
| In-sample majority class | 58.5% |
| Seeded uniform choice | 15.4% |

These are diagnostic baselines across the full item set. Straight-line nearest exit applies directly to exit-choice tasks, the majority result uses labels from the evaluated items, and uniform choice receives no credit on items without options.

The live Claude Haiku 4.5 attempt received 65 provider errors because the account had insufficient credit. It yielded zero scored model responses. The audit packet contains 20 sampled originals and three blank reviewer sheets. The human audit is pending.

## Reproduce or inspect

The recorded bundle was generated at `c058150`. Build in a fresh directory to reproduce the sample without overwriting the evidence.

```sh
uv run evacfactory build --seed 7 --n 8 --tier 1 --out data/builds/pilot-tier1
uv run evacfactory verify --build data/builds/pilot-tier1 --strict
uv run evacfactory audit-sample --build data/builds/pilot-tier1 --n 20 --seed 99 --out data/builds/pilot-audit
uv run evacfactory card --build data/builds/pilot-tier1 --runs "" --out data/builds/pilot-reports/VALIDITY_CARD.md --reports data/builds/pilot-reports
```

After installing the frontend dependencies and running `npm --prefix web run build`, serve the pilot and its matching card.

```sh
uv run evacfactory serve --build data/builds/pilot-tier1 --runs data/runs/pilot-tier1-haiku45 --reports data/builds/pilot-reports --mode replay --host 127.0.0.1
```

To retry the provider evaluation after funding the account, use a fresh run ID and pass its run directory to `card --runs` and `serve --runs`.

```sh
uv run evacfactory eval --build data/builds/pilot-tier1 --models claude-haiku-4-5-20251001 --sample 0 --run-id pilot-tier1-haiku45-r2 --max-usd 1
```
