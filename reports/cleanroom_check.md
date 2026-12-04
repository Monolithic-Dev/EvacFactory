# Clean-Room & Packaging Verification

- **Dependency lock:** `uv.lock` + `web/package-lock.json` present.
- **Offline verification:** `tests/e2e/test_build_verify.py` and `tests/e2e/test_cleanroom_local.py` verify `build` + `verify --strict` with no API keys.
- **Static & Docker:** Multi-stage `Dockerfile` builds `web/dist` via `node:20-slim` and serves `make demo` via `python:3.11-slim`.
