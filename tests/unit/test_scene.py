from evacfactory.core.hashing import canonical_json
from evacfactory.core.schemas import MarkerKind, RoomKind
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.scene import compute_legend_items, sample_scene


def test_scene_deterministic_bytes() -> None:
    k = EvacKnobs(n_rooms=14, archetype="double_loaded")
    s1 = sample_scene(7, 42, knobs=k)
    s2 = sample_scene(7, 42, knobs=k)
    assert canonical_json(s1) == canonical_json(s2)


def test_substreams_independent() -> None:
    k0 = EvacKnobs(n_rooms=14, clutter=0)
    k3 = EvacKnobs(n_rooms=14, clutter=3)
    s0 = sample_scene(7, 10, knobs=k0)
    s3 = sample_scene(7, 10, knobs=k3)
    assert s0.rooms == s3.rooms
    assert s0.doors == s3.doors


def test_legend_items_exact() -> None:
    scene = sample_scene(7, 11, knobs=EvacKnobs(n_rooms=12, n_hazards=1, n_stairs=1, lift=True))
    assert scene.legend_items == compute_legend_items(scene)
    assert "fire" in scene.legend_items
    assert "scale_bar" in scene.legend_items
    assert "north_arrow" in scene.legend_items


def test_start_marker_constraints() -> None:
    scene = sample_scene(7, 12, knobs=EvacKnobs(n_rooms=14, n_hazards=1, n_stairs=1, lift=True))
    starts = [m for m in scene.markers if m.kind == MarkerKind.YOU_ARE_HERE]
    assert len(starts) == 1
    sm = starts[0]
    room = next(r for r in scene.rooms if r.id == sm.room_id)
    assert room.hazard is None
    assert room.kind not in (RoomKind.LIFT, RoomKind.STAIR)
    assert sm.x >= room.x0 + 2
    assert sm.x <= room.x1 - 2
    assert sm.y >= room.y0 + 2
    assert sm.y <= room.y1 - 2


def test_hazard_only_on_room_or_lobby() -> None:
    scene = sample_scene(7, 13, knobs=EvacKnobs(n_rooms=16, n_hazards=2, n_stairs=1, lift=True))
    for r in scene.rooms:
        if r.hazard is not None:
            assert r.kind in (RoomKind.ROOM, RoomKind.LOBBY)
