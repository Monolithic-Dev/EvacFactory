from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.scene import sample_scene


def test_door_on_shared_wall() -> None:
    scene = sample_scene(7, 1, knobs=EvacKnobs(n_rooms=14, archetype="double_loaded"))
    assert scene.invariant_violations() == []


def test_door_margin_from_ends() -> None:
    scene = sample_scene(7, 2, knobs=EvacKnobs(n_rooms=16, archetype="cross"))
    assert scene.invariant_violations() == []


def test_no_overlapping_doors_on_wall() -> None:
    scene = sample_scene(7, 3, knobs=EvacKnobs(n_rooms=18, loop_density=1.0))
    by_wall: dict[tuple[str, int], list[tuple[int, int]]] = {}
    for d in scene.doors:
        by_wall.setdefault((d.wall.orient, d.wall.line), []).append((d.wall.t0, d.wall.t1))
    for spans in by_wall.values():
        spans_sorted = sorted(spans)
        for a, b in zip(spans_sorted, spans_sorted[1:], strict=False):
            assert a[1] + 2 <= b[0]


def test_every_room_has_door() -> None:
    scene = sample_scene(7, 4, knobs=EvacKnobs(n_rooms=14))
    has_door = set()
    for d in scene.doors:
        has_door.add(d.a)
        if d.b != "OUT":
            has_door.add(d.b)
    for r in scene.rooms:
        if r.kind.value != "corridor":
            assert r.id in has_door


def test_exit_labels_unique_and_on_perimeter() -> None:
    scene = sample_scene(7, 5, knobs=EvacKnobs(n_rooms=14, n_exits=4))
    exits = [d for d in scene.doors if d.b == "OUT"]
    assert len(exits) == 4
    labels = [e.exit_label for e in exits]
    assert len(set(labels)) == 4
    assert scene.invariant_violations() == []


def test_at_least_one_step_free_exit() -> None:
    for idx in range(1, 15):
        scene = sample_scene(7, idx, knobs=EvacKnobs(n_rooms=12, n_exits=3))
        exits = [d for d in scene.doors if d.b == "OUT"]
        assert any(e.step_free for e in exits)
