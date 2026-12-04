# Tier 1 benchmark pilot

Seed 7 generated eight original evacuation scenes and 65 accepted items across seven skills. The build includes four complete three-variant groups and zero complete five-variant groups. All stored answers agreed with the evacuation pixel solver on this build. Strict verification passed locally with OCR skipped because Tesseract was unavailable. See [build provenance, gate results, and local baseline breakdowns](evidence.json).

| Local baseline | Accuracy over 65 items |
| --- | ---: |
| Straight-line nearest exit | 12.3% |
| In-sample majority class | 58.5% |
| Seeded uniform choice | 15.4% |

These are diagnostic baselines across the full item set. Straight-line nearest exit applies directly to exit-choice tasks, the majority result uses labels from the evaluated items, and uniform choice receives no credit on items without options.

The live Claude Haiku 4.5 attempt received 65 provider errors because the account had insufficient credit. It yielded zero scored responses for that model. The audit packet contains 20 sampled originals and three blank reviewer sheets. The human audit is pending.

Linux clean-room verification also passed with Tesseract enabled. That fresh eight-scene build accepted eight items and rejected 25 candidates at OCR. The 65-item Windows artifact used for evaluation was generated with the OCR gate skipped because Tesseract was unavailable. These are different builds.

## Reproduce or inspect

The recorded bundle was generated at `c058150`. Build in a fresh directory to reproduce the sample without overwriting the evidence.

```sh
uv run evacfactory build --seed 7 --n 8 --tier 1 --out data/builds/pilot-tier1
uv run evacfactory verify --build data/builds/pilot-tier1 --strict
uv run evacfactory audit-sample --build data/builds/pilot-tier1 --n 20 --seed 99 --out data/builds/pilot-audit
uv run evacfactory card --build data/builds/pilot-tier1 --runs "" --out data/builds/pilot-reports/VALIDITY_CARD.md --reports data/builds/pilot-reports
```

After installing the frontend dependencies and running `npm --prefix web run build`, serve the pilot and its matching card. Set `--runs` to the directory holding the responses you want to replay.

```sh
uv run evacfactory serve --build data/builds/pilot-tier1 --runs data/runs/pilot-tier1-smolvlm-q8 --reports data/builds/pilot-reports --mode replay --host 127.0.0.1
```

To retry the provider evaluation after funding the account, use a fresh run ID and pass its run directory to `card --runs` and `serve --runs`.

```sh
uv run evacfactory eval --build data/builds/pilot-tier1 --models claude-haiku-4-5-20251001 --sample 0 --run-id pilot-tier1-haiku45-r2 --max-usd 1
```

### Local vision model

| Run | Items | Format failures | Correct |
| --- | ---: | ---: | ---: |
| Primary prompt (`p1`) | 65 | 65 | 0 |
| Exploratory structured diagnostic | 12 | 0 | 0 |

Both runs completed with zero provider errors and no paid inference. Under the analysis plan, format failures count as incorrect. The exploratory run abstained on seven items. Because the experiment changed the image ordering and output constraint together, it does not isolate their individual effects. See [run provenance and measurements](local-model.json).

The local runner uses [llama.cpp b12977](https://github.com/ggml-org/llama.cpp/releases/tag/b12977) and the pinned Q8_0 model and projector from [SmolVLM-500M-Instruct-GGUF](https://huggingface.co/ggml-org/SmolVLM-500M-Instruct-GGUF/tree/72e986006ef53e37cdd3f6d4241c90b0f01df376). Run the server on loopback and use fresh run IDs to repeat the evaluation.

```sh
llama-server --model SmolVLM-500M-Instruct-Q8_0.gguf --mmproj mmproj-SmolVLM-500M-Instruct-Q8_0.gguf --alias smolvlm-500m-instruct-q8_0 --host 127.0.0.1 --port 8107 --parallel 1 --ctx-size 4096 --threads 8 --threads-batch 8 --gpu-layers 0 --no-mmproj-offload
uv run python scripts/run_local_pilot.py --run-id pilot-tier1-smolvlm-q8
uv run python scripts/run_local_pilot.py --structured --run-id pilot-tier1-smolvlm-structured
```

The structured diagnostic uses the same checkpoint and prompt, passes the image before the text, and constrains decoding to a JSON answer object. It is exploratory and uses a smaller set of whole question groups.
