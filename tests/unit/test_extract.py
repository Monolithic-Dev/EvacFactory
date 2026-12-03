from evacfactory.core.schemas import Patch
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.scene import sample_scene
from evacfactory.verify.oracle2.extract import extract_structure
from evacfactory.verify.oracle2.idbuffer import ElementIndex, rasterize


def test_rooms_separated_by_walls() -> None:
    scene = sample_scene(7, 1, knobs=EvacKnobs(n_rooms=10))
    idbuf, flags = rasterize(scene, px_per_cell=12.0, origin_px=(20, 20), size_px=(1200, 900))
    struct = extract_structure(idbuf, flags, 12.0, ElementIndex.from_scene(scene))
    assert len(struct.rooms) == len(scene.rooms)


def test_door_adjacency() -> None:
    scene = sample_scene(7, 2, knobs=EvacKnobs(n_rooms=10))
    idbuf, flags = rasterize(scene, px_per_cell=12.0, origin_px=(20, 20), size_px=(1200, 900))
    struct = extract_structure(idbuf, flags, 12.0, ElementIndex.from_scene(scene))
    for d in scene.doors:
        assert d.id in struct.doors
        if d.b == "OUT":
            assert len(struct.doors[d.id].rooms) == 1
        else:
            assert len(struct.doors[d.id].rooms) == 2


def test_unknown_elements_under_patch() -> None:
    scene = sample_scene(7, 3, knobs=EvacKnobs(n_rooms=10))
    target = scene.doors[0].id
    scene.patch = Patch(element_id=target, margin_cells=2)
    idbuf, flags = rasterize(scene, px_per_cell=12.0, origin_px=(20, 20), size_px=(1200, 900))
    struct = extract_structure(idbuf, flags, 12.0, ElementIndex.from_scene(scene))
    assert target in struct.unknown
