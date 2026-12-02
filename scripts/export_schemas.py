"""Export JSON Schemas for core models to docs/schemas/."""

import json
from pathlib import Path

from evacfactory.core.schemas import GateResult, Item, RenderMeta, Response, SceneSpec, Score

MODELS = {
    "SceneSpec": SceneSpec,
    "Item": Item,
    "Response": Response,
    "Score": Score,
    "RenderMeta": RenderMeta,
    "GateResult": GateResult,
}


def main() -> None:
    out_dir = Path("docs/schemas")
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, cls in MODELS.items():
        schema = cls.model_json_schema()
        (out_dir / f"{name}.schema.json").write_text(
            json.dumps(schema, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    print(f"Exported {len(MODELS)} schemas to {out_dir}")


if __name__ == "__main__":
    main()
