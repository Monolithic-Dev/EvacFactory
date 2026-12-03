from evacfactory.core.schemas import (
    Door,
    Grid,
    Knobs,
    Marker,
    MarkerKind,
    Room,
    RoomKind,
    SceneSpec,
    Wall,
)
from evacfactory.harness.probes import parse_probe, score_probe, truth_graph


def test_truth_graph_and_probe_f1() -> None:
    scene = SceneSpec(
        scene_id="evac-s0001-n0001",
        seed=1,
        base_seed=1,
        index=1,
        config_hash="sha256:0",
        knobs=Knobs(),
        grid=Grid(width=20, height=16),
        rooms=[
            Room(id="R01", kind=RoomKind.CORRIDOR, x0=0, y0=0, x1=20, y1=6, label="Corridor C1"),
            Room(id="R02", kind=RoomKind.ROOM, x0=0, y0=6, x1=10, y1=16, label="Room 1"),
        ],
        doors=[
            Door(id="D01", a="R01", b="R02", wall=Wall(orient="h", line=6, t0=4, t1=6)),
            Door(
                id="D02",
                a="R01",
                b="OUT",
                wall=Wall(orient="v", line=0, t0=2, t1=4),
                exit_label="A",
            ),
        ],
        markers=[Marker(id="M01", kind=MarkerKind.YOU_ARE_HERE, room_id="R02", x=5.0, y=10.0)],
    )
    truth = truth_graph(scene)
    pred = parse_probe(
        '{"rooms":["Corridor C1","Room 1"],"connections":[["Room 1","Corridor C1"]],'
        '"blocked":[],"exits":[{"label":"A","attached_to":"Corridor C1","blocked":false}]}'
    )
    res = score_probe(truth, pred, run_id="r1p", item_id="i1", model_id="m1")
    assert res.edge_f1 == 1.0
    assert res.blocked_f1 == 1.0
    assert res.exit_f1 == 1.0
    assert res.graph_exact is True
