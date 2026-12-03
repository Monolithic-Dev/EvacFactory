from pathlib import Path

from evacfactory.core.plugin import GateContext
from evacfactory.families.evac.render.cad import render_cad
from evacfactory.pipeline import generate_items
from evacfactory.verify.gates.registry import run_item_gates


def test_gates_on_smoke_build(tmp_path: Path) -> None:
    total = 0
    passed = 0
    for bundle in generate_items(base_seed=1, n=12, tier=0, out_dir=tmp_path, render=False):
        if not bundle.items:
            continue
        res = render_cad(bundle.scene, tmp_path)
        for item in bundle.items:
            total += 1
            results = run_item_gates(
                GateContext(
                    scene=bundle.scene,
                    item=item,
                    render_meta=res.render_meta,
                    image_path=res.image_path,
                ),
                stop_on_fail=True,
            )
            if all(r.passed for r in results.values()):
                passed += 1

    assert total > 0
    assert (passed / total) >= 0.85
