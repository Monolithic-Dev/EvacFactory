"""Pure scene edit application for metamorphic twins (`flip`, `dist`)."""

from __future__ import annotations

from evacfactory.core.schemas import Edit, Marker, MarkerKind, SceneSpec, Variant


def apply_edit(
    scene: SceneSpec,
    edit: Edit,
    *,
    variant: Variant = Variant.FLIP,
    qidx: int = 1,
) -> SceneSpec:
    """Return a new SceneSpec with `edit` applied."""
    out = scene.model_copy(deep=True)
    out.parent_scene_id = scene.scene_id
    out.variant = variant
    out.edit = edit
    out.scene_id = f"{scene.scene_id}-q{qidx:02d}-{variant.value}"

    if edit.type in ("toggle_blocked", "toggle_irrelevant_door"):
        for d in out.doors:
            if d.id == edit.target_id:
                d.blocked = not d.blocked
                break
    elif edit.type == "set_step_free":
        for d in out.doors:
            if d.id == edit.target_id:
                d.step_free = bool(edit.to_val) if edit.to_val is not None else (not d.step_free)
                break
    elif edit.type == "add_hazard":
        for r in out.rooms:
            if r.id == edit.target_id:
                r.hazard = "fire"
                break
    elif edit.type == "move_hazard":
        for r in out.rooms:
            if r.id == edit.from_val:
                r.hazard = None
            if r.id == edit.to_val:
                r.hazard = "fire"
    elif edit.type == "rotate_north":
        if edit.to_val in (0, 90, 180, 270):
            out.north_deg = edit.to_val
        else:
            out.north_deg = ((out.north_deg + 90) % 360)  # type: ignore[assignment]
    elif edit.type == "add_marker":
        if isinstance(edit.to_val, dict):
            out.markers.append(Marker(**edit.to_val))
        else:
            r = next((rm for rm in out.rooms if rm.id == edit.target_id), out.rooms[0])
            out.markers.append(
                Marker(
                    id=f"M{len(out.markers) + 1:02d}",
                    kind=MarkerKind.EXTINGUISHER,
                    room_id=r.id,
                    x=(r.x0 + r.x1) / 2.0,
                    y=(r.y0 + r.y1) / 2.0,
                )
            )
    elif edit.type == "remove_marker":
        out.markers = [m for m in out.markers if m.id != edit.target_id]
    elif edit.type == "shuffle_clutter":
        out.knobs.clutter = (out.knobs.clutter + 1) % 4
    elif edit.type == "restyle_labels":
        out.knobs.label_density = 2 if out.knobs.label_density != 2 else 1

    from evacfactory.families.evac.scene import compute_legend_items

    out.legend_items = compute_legend_items(out)
    return out
