"""Environment verification script (Tesseract, fonts, Pillow RAQM)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytesseract
from PIL import features

REQUIRED_FONTS = [
    Path("assets/fonts/NotoSans-Regular.ttf"),
    Path("assets/fonts/NotoSans-Bold.ttf"),
    Path("assets/fonts/OFL.txt"),
]


def check_environment() -> tuple[bool, dict[str, object]]:
    report: dict[str, object] = {}
    ok = True

    try:
        tess_ver = str(pytesseract.get_tesseract_version())
        report["tesseract"] = {"ok": True, "version": tess_ver}
    except Exception as exc:
        report["tesseract"] = {"ok": False, "error": str(exc)}
        ok = False

    missing_fonts = [str(p) for p in REQUIRED_FONTS if not p.exists() or p.stat().st_size == 0]
    report["fonts"] = {"ok": len(missing_fonts) == 0, "missing": missing_fonts}
    if missing_fonts:
        ok = False

    raqm_ok = bool(features.check("raqm"))
    report["pillow_raqm"] = {"ok": raqm_ok, "warning_only": True}

    return ok, report


def main() -> int:
    ok, report = check_environment()
    print(json.dumps(report, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
