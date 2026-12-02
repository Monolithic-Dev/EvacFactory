from evacfactory.core.hashing import canonical_json, config_hash


def test_canonical_json_stable_key_order() -> None:
    a = {"b": 2, "a": 1, "nested": {"z": True, "a": False}}
    b = {"nested": {"a": False, "z": True}, "a": 1, "b": 2}
    assert canonical_json(a) == canonical_json(b)
    assert config_hash(a) == config_hash(b)


def test_float_rounding_3dp() -> None:
    obj = {"x": 1.23456789, "arr": [0.0001, -0.0001, 3.14159]}
    out = canonical_json(obj).decode("utf-8")
    assert out == '{"arr":[0.0,0.0,3.142],"x":1.235}'
