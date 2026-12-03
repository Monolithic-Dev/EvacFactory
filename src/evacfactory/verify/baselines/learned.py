"""Learned shortcut baselines: B05 (text), B06 (metadata), B07 (image stats)."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from evacfactory.analysis.stats import wilson_ci
from evacfactory.core.io import read_jsonl
from evacfactory.core.schemas import Item, SceneSpec


def _meta_features(it: Item, sc: SceneSpec | None) -> list[float]:
    k = it.difficulty.knobs
    n_rooms = float(k.get("n_rooms", len(sc.rooms) if sc else 10))
    n_exits = float(k.get("n_exits", 3))
    loop_d = float(k.get("loop_density", 0.3))
    n_blk = float(k.get("n_blocked", 1))
    n_haz = float(k.get("n_hazards", 0))
    north = float(sc.north_deg if sc else k.get("north_deg", 0))
    q_len = float(len(it.question_text))
    n_opts = float(len(it.options) if it.options else 0)
    return [n_rooms, n_exits, loop_d, n_blk, n_haz, north, q_len, n_opts]


def _image_features(build_dir: Path, image_path: str) -> np.ndarray:
    if not image_path or not (build_dir / image_path).is_file():
        return np.zeros(16 * 16 + 24, dtype=np.float32)
    img = Image.open(build_dir / image_path).convert("RGB")
    gray = np.asarray(img.convert("L").resize((16, 16)), dtype=np.float32).flatten() / 255.0
    rgb = np.asarray(img.resize((32, 32)), dtype=np.float32)
    hist_parts = [
        np.histogram(rgb[:, :, c], bins=8, range=(0, 256))[0].astype(np.float32) for c in range(3)
    ]
    hist = np.concatenate(hist_parts)
    hist /= max(1.0, float(hist.sum()))
    return np.concatenate([gray, hist])


def _eval_skill_classifier(
    train_items: list[Item],
    test_items: list[Item],
    train_scenes: dict[str, SceneSpec],
    test_scenes: dict[str, SceneSpec],
    train_dir: Path,
    test_dir: Path,
    mode: str,
) -> dict[str, Any]:
    by_skill_tr: dict[str, list[Item]] = defaultdict(list)
    by_skill_te: dict[str, list[Item]] = defaultdict(list)
    for it in train_items:
        by_skill_tr[it.skill_id.value].append(it)
    for it in test_items:
        by_skill_te[it.skill_id.value].append(it)

    correct_all = 0
    total_all = 0
    by_skill_out: dict[str, dict[str, Any]] = {}

    for sid, te_list in sorted(by_skill_te.items()):
        tr_list = by_skill_tr.get(sid, [])
        if len(tr_list) < 6 or len({str(i.answer) for i in tr_list}) < 2:
            continue
        y_tr = [str(i.answer) for i in tr_list]
        y_te = [str(i.answer) for i in te_list]

        if mode == "B05_learned_text":
            vec = TfidfVectorizer(ngram_range=(1, 3), max_features=500)
            x_tr = vec.fit_transform([i.question_text for i in tr_list])
            x_te = vec.transform([i.question_text for i in te_list])
            clf: Any = LogisticRegression(max_iter=300)
        elif mode == "B06_learned_meta":
            x_tr = np.array([_meta_features(i, train_scenes.get(i.scene_id)) for i in tr_list])
            x_te = np.array([_meta_features(i, test_scenes.get(i.scene_id)) for i in te_list])
            clf = GradientBoostingClassifier(random_state=7)
        else:
            x_tr = np.array([_image_features(train_dir, i.image_path) for i in tr_list])
            x_te = np.array([_image_features(test_dir, i.image_path) for i in te_list])
            clf = LogisticRegression(max_iter=300)

        clf.fit(x_tr, y_tr)
        preds = clf.predict(x_te)
        k = sum(int(p == g) for p, g in zip(preds, y_te, strict=True))
        n = len(y_te)
        lo, hi = wilson_ci(k, n)
        chance = 1.0 / max(2, len(te_list[0].options) if te_list[0].options else 4)
        acc = k / n if n else 0.0
        half_w = (hi - lo) / 2.0
        leaks = (acc - chance) > half_w and (acc - chance) >= 0.05
        by_skill_out[sid] = {
            "n": n,
            "acc": round(acc, 4),
            "chance": round(chance, 4),
            "ci": [round(lo, 4), round(hi, 4)],
            "leaks": leaks,
        }
        correct_all += k
        total_all += n

    lo_a, hi_a = wilson_ci(correct_all, total_all)
    return {
        "baseline": mode,
        "n": total_all,
        "overall": round(correct_all / total_all, 4) if total_all else 0.0,
        "ci": [round(lo_a, 4), round(hi_a, 4)],
        "by_skill": by_skill_out,
        "any_leak": any(v["leaks"] for v in by_skill_out.values()),
    }


def train_and_eval(train_build: Path, test_build: Path) -> dict[str, dict[str, Any]]:
    """Train B05, B06, B07 on `train_build` and evaluate on `test_build` (asserting 0 scene overlap)."""
    tr_items: list[Item] = read_jsonl(train_build / "items.jsonl", model=Item)
    te_items: list[Item] = read_jsonl(test_build / "items.jsonl", model=Item)
    tr_scenes = {s.scene_id: s for s in read_jsonl(train_build / "scenes.jsonl", model=SceneSpec)}
    te_scenes = {s.scene_id: s for s in read_jsonl(test_build / "scenes.jsonl", model=SceneSpec)}

    overlap = set(tr_scenes) & set(te_scenes)
    if overlap:
        raise ValueError(f"Scene overlap between train and test builds: {sorted(overlap)[:5]}")

    return {
        mode: _eval_skill_classifier(
            tr_items, te_items, tr_scenes, te_scenes, train_build, test_build, mode
        )
        for mode in ("B05_learned_text", "B06_learned_meta", "B07_learned_imagestats")
    }
