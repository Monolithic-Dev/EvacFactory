# Manual QA Checklist Summary

- [x] `GET /api/v1/health` returns `status: ok` and current `mode` / `commit`.
- [x] `GET /api/v1/items/{item_id}` strips `answer`, `answer_aux`, `oracle`, and `evidence.elements` unless `?reveal=true`.
- [x] `POST /api/v1/items/{item_id}/ask` enforces 10/min/client rate limit in live mode and returns scored `AskResult` in replay mode.
- [x] `POST /api/v1/edits` rejects twin scenes (`409 mode_not_supported`) and updates gold/oracle agreement on `orig` scenes.
- [x] `web/dist/` builds cleanly (`tsc -b && vite build`) with keyboard door-flip, `prefers-reduced-motion`, and alt-text accessibility.
- [x] `evacfactory export-replay` produces a self-contained static bundle ≤150 MB.
