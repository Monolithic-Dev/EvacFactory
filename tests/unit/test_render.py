from pathlib import Path

import pytest

from evacfactory.core.constants import MIN_DOOR_GAP_PX, MIN_WALL_PX
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.render.cad import RenderTooDense, compute_layout_px, render_cad
from evacfactory.families.evac.scene import sample_scene


def test_render_hash_stable(tmp_path: Path) -> None:
    scene = sample_scene(7, 1, knobs=EvacKnobs(n_rooms=12))
    r1 = render_cad(scene, tmp_path / "a")
    r2 = render_cad(scene, tmp_path / "b")
    assert r1.image_sha256 == r2.image_sha256
    assert r1.image_path.exists()


def test_meta_boxes_inside_canvas(tmp_path: Path) -> None:
    scene = sample_scene(7, 2, knobs=EvacKnobs(n_rooms=14))
    res = render_cad(scene, tmp_path)
    meta = res.render_meta
    for el in meta.elements:
        x0, y0, x1, y1 = el.bbox_px
        assert 0 <= x0 <= x1 <= meta.width_px
        assert 0 <= y0 <= y1 <= meta.height_px


def test_legend_matches_meta(tmp_path: Path) -> None:
    scene = sample_scene(7, 3, knobs=EvacKnobs(n_rooms=12, n_hazards=1))
    res = render_cad(scene, tmp_path)
    assert res.render_meta.legend_items == scene.legend_items


def test_min_stroke_at_1024() -> None:
    for idx in range(50):
        scene = sample_scene(7, idx, knobs=EvacKnobs(n_rooms=14))
        layout = compute_layout_px(scene, resolution_long_side=1280)
        scale = 1024.0 / max(layout.width_px, layout.height_px)
        assert layout.wall_px_1x * scale >= MIN_WALL_PX - 1e-6
        assert (2.0 * layout.px_per_cell) * scale >= MIN_DOOR_GAP_PX - 1e-6
        assert layout.label_px_1x * scale >= 12.0 - 1e-6


def test_render_too_dense_raised() -> None:
    scene = sample_scene(7, 2, knobs=EvacKnobs(n_rooms=40))
    scene.grid.width = 260
    with pytest.raises(RenderTooDense):
        compute_layout_px(scene, resolution_long_side=1024)


def test_referenced_labels_always_drawn(tmp_path: Path) -> None:
    scene = sample_scene(7, 4, knobs=EvacKnobs(n_rooms=12, label_density=0))
    ref_id = scene.rooms[0].id
    res = render_cad(scene, tmp_path, referenced_ids={ref_id})
    drawn_ids = {lb.element_id for lb in res.render_meta.label_boxes}
    assert ref_id in drawn_ids


def test_clutter_avoids_doors(tmp_path: Path) -> None:
    scene = sample_scene(7, 5, knobs=EvacKnobs(n_rooms=12, clutter=3))
    res = render_cad(scene, tmp_path)
    door_boxes = [el.bbox_px for el in res.render_meta.elements if el.kind == "door"]
    for cb in res.render_meta.clutter_boxes:
        for db in door_boxes:
            overlap = not (cb[2] <= db[0] or db[2] <= cb[0] or cb[3] <= db[1] or db[3] <= cb[1])
            assert not overlap
