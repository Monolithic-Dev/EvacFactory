from evacfactory.core import constants as c


def test_constants_match_registry() -> None:
    assert c.CELL_M == 0.5
    assert c.MIN_ROOM_CELLS == 6
    assert c.MARGIN_ABS_M == 2.0
    assert c.MARGIN_REL == 0.10
    assert c.NUM_TOL_ABS_M == 1.0
    assert c.NUM_TOL_REL == 0.05
    assert c.O2_NUM_TOL_ABS_M == 0.5
    assert c.O2_NUM_TOL_REL == 0.02
    assert c.VIS_MIN == 0.9
    assert c.OCR_MAX_NLED == 0.10
    assert c.MIN_WALL_PX == 2
    assert c.MIN_DOOR_GAP_PX == 8
    assert c.PHASH_HAMMING_MAX == 6
    assert c.WL_ITER == 3
    assert c.FLIP_MAX_DIFF_FRAC == 0.03
    assert c.BALANCE_P_MIN == 0.05
    assert c.AUDIT_N == 120
    assert c.AUDITORS == 3
    assert c.DEFAULT_RES == 1280
    assert c.PUBLIC_SEED_MAX == 9999
    assert c.ANS_CBD == "Cannot be determined"
    assert c.ANS_NO_EXIT == "No exit is reachable"
    assert c.SEVERITY_WEIGHTS == {"critical": 1.0, "major": 0.5, "minor": 0.1}
    assert c.BAND_EDGES == (0.33, 0.66)
    assert c.CORRIDOR_WIDTH_CELLS == (4, 6)
    assert c.DOOR_WIDTH_CELLS == (2, 3)
    assert c.ID_REGEX == r"^[a-z0-9_\-]{1,96}$"
