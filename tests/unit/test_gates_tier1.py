"""Tests for Phase 7 Tier-1 gates: G10_lexical_leak and G11_twin_validity."""

from __future__ import annotations

from evacfactory.core.constants import ANS_CBD
from evacfactory.core.plugin import GateContext
from evacfactory.core.schemas import (
    AnswerType,
    Band,
    Difficulty,
    Evidence,
    Item,
    OracleResult,
    Patch,
    SkillId,
    Variant,
)
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.scene import sample_scene
from evacfactory.verify.gates import g10_lexical_leak, g11_twin_validity


def _make_item(
    item_id: str,
    answer: str,
    question_text: str,
    variant: Variant = Variant.ORIG,
    answer_aux: dict | None = None,
) -> Item:
    return Item(
        item_id=item_id,
        group_id="grp-1",
        scene_id="s1",
        build_id="b1",
        base_seed=7,
        index=0,
        skill_id=SkillId.SK02_NEAREST_EXIT,
        variant=variant,
        question_text=question_text,
        answer_type=AnswerType.CHOICE,
        options=["Cannot be determined", "No exit is reachable", "E1", "E2", "E3"],
        answer=answer,
        answer_aux=answer_aux or {},
        image_path="images/s1.png",
        image_sha256="0" * 64,
        idbuf_path="",
        overlay_path="",
        difficulty=Difficulty(score=0.5, band=Band.MEDIUM, knobs={}),
        evidence=Evidence(elements=[], min_visibility=1.0),
        oracle=OracleResult(o1_answer=answer, o2_answer=answer, o2_status="ok"),
        severity_rule="blocked_as_safety_critical",
    )


def test_g10_detects_planted_lexical_leak() -> None:
    items: list[Item] = []
    # Plant a 100% deterministic correlation between template/prefix and answer across 30 items
    for i in range(30):
        if i % 2 == 0:
            items.append(
                _make_item(
                    f"it_{i}",
                    answer="E1",
                    question_text="Alpha prefix always predicts first exit?",
                    answer_aux={"template_id": "tpl_alpha"},
                )
            )
        else:
            items.append(
                _make_item(
                    f"it_{i}",
                    answer="E2",
                    question_text="Beta prefix always predicts second exit?",
                    answer_aux={"template_id": "tpl_beta"},
                )
            )
    res = g10_lexical_leak.GATE.check(GateContext(accepted_items=items))
    assert not res.passed
    assert res.reason_code == "LEXICAL_LEAK"


def test_g11_known_bad_twins() -> None:
    scene = sample_scene(7, 42, knobs=EvacKnobs(n_rooms=10))
    # 1. Flip twin whose answer matches orig_answer -> fail
    bad_flip = _make_item(
        "f1",
        answer="E1",
        question_text="Q",
        variant=Variant.FLIP,
        answer_aux={"orig_answer": "E1", "flip_diff_frac": 0.05},
    )
    res1 = g11_twin_validity.GATE.check(GateContext(scene=scene, item=bad_flip))
    assert not res1.passed
    assert res1.reason_code == "TWIN_FAIL"

    # 2. Flip twin exceeding locality diff -> fail
    bad_flip_loc = _make_item(
        "f2",
        answer="E2",
        question_text="Q",
        variant=Variant.FLIP,
        answer_aux={"orig_answer": "E1", "flip_diff_frac": 0.50},
    )
    res2 = g11_twin_validity.GATE.check(GateContext(scene=scene, item=bad_flip_loc))
    assert not res2.passed
    assert res2.reason_code == "TWIN_FAIL"

    # 3. Dist twin whose answer changed -> fail
    bad_dist = _make_item(
        "d1",
        answer="E2",
        question_text="Q",
        variant=Variant.DIST,
        answer_aux={"orig_answer": "E1"},
    )
    res3 = g11_twin_validity.GATE.check(GateContext(scene=scene, item=bad_dist))
    assert not res3.passed
    assert res3.reason_code == "TWIN_FAIL"

    # 4. Abl twin not returning ANS_CBD -> fail (bypass model validator via model_construct to test G11 directly)
    bad_abl = Item.model_construct(
        **{
            **_make_item(
                "a1",
                answer=ANS_CBD,
                question_text="Q",
                variant=Variant.ABL,
                answer_aux={"orig_answer": "E1"},
            ).model_dump(),
            "answer": "E1",
        }
    )
    res4 = g11_twin_validity.GATE.check(GateContext(scene=scene, item=bad_abl))
    assert not res4.passed
    assert res4.reason_code == "TWIN_FAIL"

    # 5. Valid abl twin (with scene.patch set) -> pass
    scene_patched = scene.model_copy(deep=True)
    scene_patched.patch = Patch(element_id=scene.doors[0].id)
    good_abl = _make_item(
        "a2",
        answer=ANS_CBD,
        question_text="Q",
        variant=Variant.ABL,
        answer_aux={"orig_answer": "E1"},
    )
    res5 = g11_twin_validity.GATE.check(GateContext(scene=scene_patched, item=good_abl))
    assert res5.passed
