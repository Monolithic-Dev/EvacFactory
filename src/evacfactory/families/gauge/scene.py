"""Deterministic gauge panel scene generator."""

from __future__ import annotations

from evacfactory.core.rng import make_streams, scene_seed
from evacfactory.core.schemas import RenderConfig
from evacfactory.families.gauge.knobs import GaugeKnobs
from evacfactory.families.gauge.schemas import Dial, GaugeScene

DIAL_VOCAB: tuple[tuple[str, float, float, float], ...] = (
    ("bar", 0.0, 10.0, 2.0),
    ("C", 0.0, 120.0, 20.0),
    ("rpm", 0.0, 6000.0, 1000.0),
    ("V", 0.0, 250.0, 50.0),
)


def sample_scene(
    base_seed: int,
    index: int,
    knobs: GaugeKnobs | None = None,
) -> GaugeScene:
    k = knobs or GaugeKnobs()
    s = scene_seed(base_seed, index)
    streams = make_streams(s)
    rng = streams.layout

    dials: list[Dial] = []
    for i in range(k.n_dials):
        unit, vmin, vmax, tick = DIAL_VOCAB[int(rng.integers(0, len(DIAL_VOCAB)))]
        span = vmax - vmin
        rz_frac = float(rng.uniform(0.10, 0.25))
        rz_len = rz_frac * span
        # Place red zone near the upper end of the dial
        red_hi = vmax
        red_lo = round(vmax - rz_len, 4)

        # Sample value with >= 3% span margin from red_lo and dial endpoints
        margin = 0.03 * span
        in_red = bool(rng.random() < k.red_zone_prob)
        if in_red and (red_hi - red_lo) > 2.0 * margin:
            val = float(rng.uniform(red_lo + margin, red_hi - margin))
        else:
            hi_safe = max(vmin + margin, red_lo - margin)
            val = float(rng.uniform(vmin + margin, hi_safe))

        dials.append(
            Dial(
                id=f"D{i + 1:02d}",
                label=f"G{i + 1}",
                min=vmin,
                max=vmax,
                unit=unit,
                value=round(val, 3),
                red_lo=red_lo,
                red_hi=red_hi,
                tick=tick,
            )
        )

    return GaugeScene(
        scene_id=f"gauge-s{base_seed:04d}-n{index:04d}",
        seed=s,
        base_seed=base_seed,
        index=index,
        knobs=k.model_dump(mode="json"),
        render=RenderConfig(resolution_long_side=k.resolution_long_side),
        dials=dials,
        clutter_seed=int(streams.render.integers(0, 100000)),
    )
