import numpy as np
import pytest

from evacfactory.core.schemas import Band, Style
from evacfactory.families.evac.knobs import (
    EvacKnobs,
    InvalidKnob,
    audited_of,
    band_of,
    sample_knobs,
    scene_difficulty,
    tier_of,
)


def test_out_of_range_raises_invalid_knob() -> None:
    with pytest.raises(InvalidKnob):
        EvacKnobs(n_rooms=5)
    with pytest.raises(InvalidKnob):
        EvacKnobs(n_rooms=41)
    with pytest.raises(InvalidKnob):
        EvacKnobs(north_deg=45)
    with pytest.raises(InvalidKnob):
        EvacKnobs(resolution_long_side=500)


def test_tier_and_audited_rules() -> None:
    k0 = EvacKnobs()
    assert tier_of(k0) == 0
    assert audited_of(k0) is True

    k1 = EvacKnobs(style=Style.BLUEPRINT, degradation=1)
    assert tier_of(k1) == 1
    assert audited_of(k1) is True

    k2 = EvacKnobs(style=Style.POSTER, degradation=3)
    assert tier_of(k2) == 2
    assert audited_of(k2) is False

    k2_lang = EvacKnobs(label_lang="hi")
    assert tier_of(k2_lang) == 2
    assert audited_of(k2_lang) is False


def test_scene_difficulty_formula() -> None:
    k = EvacKnobs(n_rooms=6, loop_density=0.0, clutter=0, degradation=0, label_density=0)
    assert scene_difficulty(k) == pytest.approx(0.0)
    assert band_of(scene_difficulty(k)) == Band.EASY

    k_hard = EvacKnobs(n_rooms=40, loop_density=1.0, clutter=3, degradation=2, label_density=2)
    assert scene_difficulty(k_hard) == pytest.approx(0.85)
    assert band_of(scene_difficulty(k_hard)) == Band.HARD


def test_band_sampling_ranges() -> None:
    rng = np.random.default_rng(123)
    for _ in range(10):
        ke = sample_knobs(rng, band=Band.EASY, tier=0)
        assert 6 <= ke.n_rooms <= 12
        assert 0.0 <= ke.loop_density <= 0.2
        assert 0 <= ke.clutter <= 1
        assert tier_of(ke) == 0

        kh = sample_knobs(rng, band=Band.HARD, tier=0)
        assert 22 <= kh.n_rooms <= 40
        assert 0.4 <= kh.loop_density <= 1.0
        assert 2 <= kh.clutter <= 3
