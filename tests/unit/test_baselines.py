from pathlib import Path

from evacfactory.pipeline import generate_items
from evacfactory.verify.baselines.b03_euclid_nearest import evaluate as eval_b03
from evacfactory.verify.baselines.b04_majority_prior import evaluate as eval_b04
from evacfactory.verify.baselines.b08_random import evaluate as eval_b08
from evacfactory.verify.baselines.b08_random import expected_accuracy


def test_baselines_run_on_generated_items(tmp_path: Path) -> None:
    items = []
    scenes = {}
    for b in generate_items(base_seed=1, n=8, tier=0, out_dir=tmp_path, render=False):
        scenes[b.scene.scene_id] = b.scene
        items.extend(b.items)
    assert len(items) > 0

    r3 = eval_b03(items, scenes)
    r4 = eval_b04(items)
    r8 = eval_b08(items)
    assert 0.0 <= r3["overall"] <= 1.0
    assert 0.0 <= r4["overall"] <= 1.0
    assert 0.0 <= r8["overall"] <= 1.0
    assert 0.0 <= expected_accuracy(items) <= 1.0
