# Known Issues & Deviations

1. **Local Tesseract binary optional on Windows:** `G05_ocr` automatically skips with `OCR_SKIPPED` if `tesseract` is not installed on `PATH` (in Docker and Linux CI, `tesseract-ocr` is installed and active).
2. **Live model evaluation requires provider credentials:** Offline `make demo` (replay mode) and `make verify` require zero API keys. Live model calls (`eval`, `probe`, live `Ask Model`) require `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GOOGLE_API_KEY`, or `OPENAI_COMPAT_API_KEY`.
3. **Gauge second-family scope:** `families/gauge/` is intentionally scoped to 6 skills (`gk01`–`gk06`), `cad` style, and `orig`/`flip`/`dist` variants to demonstrate `Plugin` reuse without duplicating the full `evac` twin/persona suite.
4. **Windows `pytest -n auto` memory constraint:** On Windows with Hypothesis, spawning many xdist workers can hit stack/memory limits; run `uv run pytest -q` sequentially on Windows.
