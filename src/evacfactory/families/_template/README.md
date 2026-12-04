# Adding a New Task Family in 6 Steps

Copy `src/evacfactory/families/_template/` to `src/evacfactory/families/<your_family>/` and implement:

1. **`knobs.py`**: Define `<Family>Knobs(Knobs)` and `sample_knobs(rng, band)`.
2. **`scene.py`**: Define `<Family>Scene(SceneSpecBase)` (or import from `schemas.py`) and `sample_scene(base_seed, index, knobs)` using `make_streams`.
3. **`render.py`**: Implement `render(scene, out_dir) -> RenderResult` returning image path, SHA-256, and `RenderMeta` (`elements`, `label_boxes`).
4. **`questions.py`**: Implement `Skill` classes (`preconditions`, `build_question`, `solve`, `score`) with unique family-prefixed `skill_id` strings.
5. **`oracle.py`**: Implement `oracle1(scene, question) -> Gold` (and optionally a `verify/oracle2/<family>.py` implementing `Oracle2`).
6. **`__init__.py`**: Implement `Plugin` (`knobs_model`, `sample_scene`, `render`, `skills`, `edits`, `oracle1`, `oracle2_factory`, `conformance_fixtures`) and register `REGISTRY["<family>"] = <Family>Plugin`.

Then run `uv run pytest tests/conformance/test_plugin_conformance.py` to verify schema round-trip, determinism, Oracle 1, gates, and small `build`!
