# Tier-0 Freeze Registry (`tier0-freeze`)

**Schema status:** `v1.0` (`src/evacfactory/core/version.py::SCHEMA_STATUS`)

Any change to the frozen modules below after `tier0-freeze` requires an issue labelled `freeze-exception` and approval from the squad lead + SQ10.

## Frozen Files

- `src/evacfactory/core/` (`constants.py`, `schemas.py`, `rng.py`, `hashing.py`, `io.py`, `config.py`, `plugin.py`, `version.py`)
- `src/evacfactory/families/evac/` (`knobs.py`, `archetypes.py`, `layout.py`, `doors.py`, `hazards.py`, `markers.py`, `labels.py`, `scene.py`, `difficulty.py`, `sampler.py`)
- `src/evacfactory/families/evac/render/` (`palette.py`, `symbols.py`, `meta.py`, `cad.py`, `overlay.py`)
- `src/evacfactory/families/evac/oracle/` (`persona.py`, `graph.py`)
- `src/evacfactory/families/evac/questions/` (`base.py`, `paraphrase.py`, `sk01_reachability.py`, `sk02_nearest_exit.py`, `sk04_cutoff_set.py`, `sk06_persona_route.py`, `sk07_hazard_route.py`)
- `src/evacfactory/verify/oracle2/` (`idbuffer.py`, `extract.py`, `graph2.py`, `solve2.py`, `compare.py`, `__init__.py`)
- `src/evacfactory/verify/gates/` (`g01_schema.py` … `g09_dedup.py`, `g12_determinism.py`, `registry.py`, `text.py`)
