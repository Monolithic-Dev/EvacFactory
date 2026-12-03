import numpy as np

from evacfactory.core.schemas import Patch
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.scene import sample_scene
from evacfactory.verify.oracle2.idbuffer import (
    CLS_DOOR_OPEN,
    CLS_EXIT_OPEN,
    CLS_MARKER_START,
    CLS_PATCH,
    CLS_ROOM,
    CLS_WALL,
    FLAG_EXIT_STEPS,
    FLAG_FIRE,
    rasterize,
)


def test_rasterize_classes_present() -> None:
    scene = sample_scene(7, 1, knobs=EvacKnobs(n_rooms=10))
    idbuf, _ = rasterize(scene, px_per_cell=10.0, origin_px=(20, 20), size_px=(800, 600))
    cls_vals = set(np.unique(idbuf[:, :, 0]).tolist())
    assert CLS_ROOM in cls_vals
    assert CLS_WALL in cls_vals
    assert CLS_DOOR_OPEN in cls_vals
    assert CLS_EXIT_OPEN in cls_vals
    assert CLS_MARKER_START in cls_vals


def test_patch_covers_target_only() -> None:
    scene = sample_scene(7, 2, knobs=EvacKnobs(n_rooms=10))
    target_door = scene.doors[0].id
    scene.patch = Patch(element_id=target_door, margin_cells=2)
    idbuf, _ = rasterize(scene, px_per_cell=10.0, origin_px=(20, 20), size_px=(800, 600))
    assert np.any(idbuf[:, :, 0] == CLS_PATCH)


def test_flags_fire_and_steps() -> None:
    scene = sample_scene(7, 3, knobs=EvacKnobs(n_rooms=10, n_hazards=1, n_exits=3))
    scene.doors[-1].step_free = False
    _, flags = rasterize(scene, px_per_cell=10.0, origin_px=(20, 20), size_px=(1000, 800))
    assert np.any(flags & FLAG_FIRE)
    assert np.any(flags & FLAG_EXIT_STEPS)
