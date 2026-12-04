"""G05_ocr: Tesseract OCR legibility check on referenced label boxes."""

from __future__ import annotations

import re
import shutil
from typing import Literal

import pytesseract
from PIL import Image, ImageOps, ImageStat

from evacfactory.core.constants import OCR_MAX_NLED
from evacfactory.core.plugin import Gate, GateContext
from evacfactory.core.schemas import GateResult
from evacfactory.verify.gates.text import nled


class G05Ocr(Gate):
    gate_id: str = "G05_ocr"
    level: Literal["scene", "item", "build"] = "item"

    def check(self, ctx: GateContext) -> GateResult:
        if ctx.item is None or ctx.render_meta is None or ctx.image_path is None:
            return GateResult(
                gate=self.gate_id,
                passed=False,
                reason_code="OCR_FAIL",
                detail={"error": "missing item, render_meta, or image_path"},
            )
        if not ctx.image_path.exists():
            return GateResult(
                gate=self.gate_id,
                passed=False,
                reason_code="OCR_FAIL",
                detail={"error": f"image not found: {ctx.image_path}"},
            )

        if shutil.which("tesseract") is None:
            return GateResult(
                gate=self.gate_id,
                passed=True,
                value={"skipped": True, "reason": "tesseract_not_installed"},
            )

        ev_set = set(ctx.item.evidence.elements)
        ref_boxes = [lb for lb in ctx.render_meta.label_boxes if lb.element_id in ev_set]
        if not ref_boxes:
            return GateResult(gate=self.gate_id, passed=True, value=0.0, threshold=OCR_MAX_NLED)

        img = Image.open(ctx.image_path).convert("L")
        w, h = img.size
        worst_nled = 0.0
        failures: list[dict[str, object]] = []

        for lb in ref_boxes:
            x0, y0, x1, y1 = lb.bbox_px
            crop = img.crop((max(0, x0), max(0, y0), min(w, x1), min(h, y1)))
            if not crop.width or not crop.height:
                failures.append({"element_id": lb.element_id, "expected": lb.text, "ocr": ""})
                worst_nled = 1.0
                continue
            if ImageStat.Stat(crop).median[0] < 128:
                crop = ImageOps.invert(crop)
            crop = crop.resize((crop.width * 3, crop.height * 3), Image.Resampling.LANCZOS)
            crop = ImageOps.expand(crop, border=12, fill=255)
            config = "--psm 7"
            if re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", lb.text):
                config += " -c tessedit_char_whitelist=0123456789"
                if "." in lb.text:
                    config += "."
                if lb.text.startswith("-"):
                    config += "-"
            text = pytesseract.image_to_string(crop, config=config)
            dist = nled(lb.text, text)
            worst_nled = max(worst_nled, dist)
            if dist > OCR_MAX_NLED:
                failures.append(
                    {
                        "element_id": lb.element_id,
                        "expected": lb.text,
                        "ocr": text.strip(),
                        "nled": round(dist, 3),
                    }
                )

        passed = len(failures) == 0
        return GateResult(
            gate=self.gate_id,
            passed=passed,
            value=round(worst_nled, 3),
            threshold=OCR_MAX_NLED,
            reason_code=None if passed else "OCR_FAIL",
            detail={"failures": failures} if failures else None,
        )


GATE = G05Ocr()
