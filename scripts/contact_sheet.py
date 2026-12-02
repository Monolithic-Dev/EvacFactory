"""Render 24 random scenes into a contact sheet PNG for visual QA."""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image

from evacfactory.core.schemas import Band
from evacfactory.families.evac.render.cad import RenderTooDense, render_cad
from evacfactory.families.evac.scene import sample_scene


def build_contact_sheet(seed: int, band: Band | None, out_path: Path, count: int = 24) -> Path:
    tmp_dir = out_path.parent / "_tmp_contact"
    thumbs: list[Image.Image] = []
    idx = 0
    while len(thumbs) < count and idx < count * 3:
        scene = sample_scene(seed, idx, band=band, tier=0)
        idx += 1
        try:
            res = render_cad(scene, tmp_dir, resolution_long_side=1024, content_addressed=False)
            im = Image.open(res.image_path).convert("RGB")
            im.thumbnail((400, 300))
            thumbs.append(im)
        except RenderTooDense:
            continue

    cols = 4
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 410, max(1, rows) * 310), (245, 245, 245))
    for i, im in enumerate(thumbs):
        r, c = divmod(i, cols)
        sheet.paste(im, (c * 410 + 5, r * 310 + 5))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="PNG")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--band", type=str, default=None)
    parser.add_argument("--out", type=Path, default=Path("reports/contact_sheet.png"))
    args = parser.parse_args()
    band = Band(args.band) if args.band else None
    out = build_contact_sheet(args.seed, band, args.out)
    print(f"Wrote contact sheet to {out}")


if __name__ == "__main__":
    main()
