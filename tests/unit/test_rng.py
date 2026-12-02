from evacfactory.core.rng import make_streams, scene_seed


def test_scene_seed_stable() -> None:
    s1 = scene_seed(7, 42)
    s2 = scene_seed(7, 42)
    s3 = scene_seed(7, 43)
    assert s1 == s2
    assert s1 != s3


def test_streams_independent() -> None:
    seed = scene_seed(7, 1)
    a = make_streams(seed)
    b = make_streams(seed)
    # Drawing 100 values from `layout` in `a` must not perturb `doors`
    for _ in range(100):
        a.layout.random()
    assert a.doors.random() == b.doors.random()
    assert a.questions.integers(0, 1000) == b.questions.integers(0, 1000)


def test_streams_reproducible() -> None:
    seed = scene_seed(99, 5)
    a = make_streams(seed)
    b = make_streams(seed)
    assert [float(a.layout.random()) for _ in range(5)] == [
        float(b.layout.random()) for _ in range(5)
    ]
